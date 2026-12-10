"""
Quão bom o modelo de falha é de verdade? Avaliação em parques novos, com o teto possível.

Responde a três críticas ao modelo:

1. "A nota é baixa" (PR-AUC ~0,05). Nem um modelo perfeito chegaria perto de 1: a queima é sorteada e
   depende de coisas que a telemetria não mede (qualidade do lote, DPS, falhas externas). Para saber o
   máximo possível, a avaliação usa um ORÁCULO: o risco verdadeiro de cada luminária no dia, que o
   simulador conhece e o modelo não. O resultado é a fração do teto: quanto do ganho possível sobre o
   acaso o modelo conseguiu, (PR-AUC do modelo − taxa de positivos) ÷ (PR-AUC do oráculo − taxa de positivos).

2. "A nota muda de um treino para outro". Em vez de um período de teste só, o modelo em produção é
   avaliado em 5 parques NOVOS (sementes 201 a 205, que ele nunca viu), um ano cada; o resultado é
   a média ± o desvio entre os parques.

3. "Fora das premissas ele piora". Nos cenários alterados (noites mais quentes, surtos em dobro, lote
   mais irregular), o oráculo também é medido. Se a fração do teto se mantém, quem piorou foi o mundo
   (mais difícil de prever para qualquer um), e não o modelo.

Uso:
    python applications/ml/src/avaliar_generalizacao.py            # 5 parques + 3 cenários (~3 min)
    (resultado em ml/models/avaliacao_generalizacao.json e no MLflow, experimento falha_14d)
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

RAIZ = Path(__file__).resolve().parent.parent
APLICACOES = RAIZ.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(APLICACOES))
sys.path.insert(0, str(APLICACOES / "simulador"))
from parque import ARQ_CALIBRACAO, Parque, carregar_premissas  # noqa: E402
from parque_features import construir_features, features_do_modelo, limpar_telemetria, linhas_para_modelo, rotular  # noqa: E402
from treinar_falha import CAPACIDADE_K, CENARIOS_ROBUSTEZ, em_k  # noqa: E402

MODELO = RAIZ / "models" / "modelo_falha.joblib"
SAIDA = RAIZ / "models" / "avaliacao_generalizacao.json"
SEMENTES_BASE = 201          # o treino usou a 17 e a prova de impacto a 101..105
HISTORICO = 100              # dias antes da avaliação (os atributos olham até 90 dias para trás)
DIAS = 365


def escala_calibrada():
    return json.loads(ARQ_CALIBRACAO.read_text(encoding="utf-8"))["escala_risco_driver_por_mes"]


def simular(semente: int, alteracoes: dict | None = None, dias: int = DIAS, escala=None,
            luminarias: int | None = None) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Telemetria + risco oculto diário de um parque novo."""
    mudancas = {"semente": semente, **(alteracoes or {})}
    if luminarias:
        mudancas.update({"luminarias": luminarias, "luminarias_minimo_por_bairro": max(1, luminarias // 20)})
    parque = Parque(carregar_premissas(mudancas), escala if escala is not None else escala_calibrada())
    ids = parque.catalogo["id_luminaria"].to_numpy()
    telemetria, riscos = [], []
    for _ in range(HISTORICO + dias):
        telemetria.append(parque.passo())
        dia = (parque.dia - timedelta(days=1)).isoformat()
        riscos.append(pd.DataFrame({"data": dia, "id_luminaria": ids, "risco_oculto": parque.risco_oculto}))
    return parque.catalogo, pd.concat(telemetria, ignore_index=True), pd.concat(riscos, ignore_index=True)


def preparar(catalogo: pd.DataFrame, telemetria: pd.DataFrame, riscos: pd.DataFrame) -> pd.DataFrame:
    limpo, _ = limpar_telemetria(telemetria)
    df = rotular(construir_features(limpo, catalogo))
    riscos = riscos.assign(data=pd.to_datetime(riscos["data"]))
    df = df.merge(riscos, on=["id_luminaria", "data"], how="left")
    inicio = df["data"].min() + pd.Timedelta(days=HISTORICO)
    return df[(df["data"] >= inicio) & df["rotulo_completo"] & linhas_para_modelo(df)
              & df["risco_oculto"].notna()].reset_index(drop=True)


def medir(df: pd.DataFrame, modelo, semente: int) -> dict:
    y = df["y"].to_numpy()
    rng = np.random.default_rng(semente)
    pontuacoes = {
        "modelo": modelo.predict_proba(df[features_do_modelo(modelo)])[:, 1],
        "oraculo": df["risco_oculto"].to_numpy(),
        "regra_horas_acumuladas": df["horas_acumuladas"].to_numpy(),
        "aleatorio": rng.uniform(size=len(df)),
    }
    taxa = float(y.mean())
    r = {"taxa_positivos": round(taxa, 5), "linhas": int(len(df)), "positivos": int(y.sum())}
    for nome, p in pontuacoes.items():
        p_k, r_k = em_k(df, p)
        r[nome] = {"pr_auc": round(float(average_precision_score(y, p)), 5),
                   "roc_auc": round(float(roc_auc_score(y, p)), 5),
                   "precision_at_k": round(p_k, 4), "recall_at_k": round(r_k, 4)}
    ganho_possivel = r["oraculo"]["pr_auc"] - taxa
    r["fracao_do_teto"] = round((r["modelo"]["pr_auc"] - taxa) / ganho_possivel, 4) if ganho_possivel > 0 else None
    return r


def resumir(resultados: list[dict]) -> dict:
    def ms(valores):
        v = np.array(valores, dtype=float)
        return {"media": round(float(v.mean()), 4), "desvio": round(float(v.std(ddof=0)), 4)}
    return {
        "modelo_pr_auc": ms([r["modelo"]["pr_auc"] for r in resultados]),
        "oraculo_pr_auc": ms([r["oraculo"]["pr_auc"] for r in resultados]),
        "regra_pr_auc": ms([r["regra_horas_acumuladas"]["pr_auc"] for r in resultados]),
        "aleatorio_pr_auc": ms([r["aleatorio"]["pr_auc"] for r in resultados]),
        "taxa_positivos": ms([r["taxa_positivos"] for r in resultados]),
        "fracao_do_teto": ms([r["fracao_do_teto"] for r in resultados]),
        "modelo_roc_auc": ms([r["modelo"]["roc_auc"] for r in resultados]),
        "oraculo_roc_auc": ms([r["oraculo"]["roc_auc"] for r in resultados]),
        "modelo_precision_at_k": ms([r["modelo"]["precision_at_k"] for r in resultados]),
        "oraculo_precision_at_k": ms([r["oraculo"]["precision_at_k"] for r in resultados]),
    }


def avaliar(parques: int = 5, sementes_cenario: int = 3, modelo=None, dias: int = DIAS,
            luminarias: int | None = None, usar_mlflow: bool = True, salvar: bool = True) -> dict:
    inicio = time.time()
    modelo = modelo if modelo is not None else joblib.load(MODELO)
    escala = escala_calibrada()
    base = []
    for s in range(SEMENTES_BASE, SEMENTES_BASE + parques):
        r = medir(preparar(*simular(s, dias=dias, escala=escala, luminarias=luminarias)), modelo, s)
        r["semente"] = s
        base.append(r)
        print(f"parque {s}: modelo {r['modelo']['pr_auc']:.3f} | oráculo {r['oraculo']['pr_auc']:.3f} | "
              f"regra {r['regra_horas_acumuladas']['pr_auc']:.3f} | acaso {r['taxa_positivos']:.3f} | "
              f"fração do teto {r['fracao_do_teto']:.0%}", flush=True)
    cenarios = {}
    for nome, alteracoes in CENARIOS_ROBUSTEZ.items():
        rs = []
        for s in range(SEMENTES_BASE, SEMENTES_BASE + sementes_cenario):
            r = medir(preparar(*simular(s, alteracoes, dias=dias, escala=escala, luminarias=luminarias)), modelo, s)
            r["semente"] = s
            rs.append(r)
        cenarios[nome] = {"alteracoes": alteracoes, "resumo": resumir(rs), "parques": rs}
        x = cenarios[nome]["resumo"]
        print(f"cenário {nome}: modelo {x['modelo_pr_auc']['media']:.3f} | oráculo {x['oraculo_pr_auc']['media']:.3f} | "
              f"fração do teto {x['fracao_do_teto']['media']:.0%}", flush=True)
    resultado = {
        "gerado_em": datetime.now().isoformat(timespec="seconds"), "dias": dias, "capacidade_k": CAPACIDADE_K,
        "sementes": [r["semente"] for r in base], "resumo": resumir(base), "parques": base,
        "cenarios": cenarios,
        "leitura": "fração do teto = (PR-AUC do modelo − taxa de positivos) ÷ (PR-AUC do oráculo − taxa de positivos)",
    }
    x = resultado["resumo"]
    print(f"\nMédia em {parques} parques novos: modelo {x['modelo_pr_auc']['media']:.3f} ± {x['modelo_pr_auc']['desvio']:.3f}, "
          f"oráculo {x['oraculo_pr_auc']['media']:.3f}, acaso {x['taxa_positivos']['media']:.3f}; "
          f"o modelo alcança {x['fracao_do_teto']['media']:.0%} ± {x['fracao_do_teto']['desvio']:.0%} do teto. "
          f"Tempo: {time.time() - inicio:.0f} s")
    if salvar:
        temporario = SAIDA.with_name(SAIDA.name + ".tmp")
        temporario.write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")
        os.chmod(temporario, 0o666)
        os.replace(temporario, SAIDA)
        print(f"Resultado em {SAIDA}")
    if usar_mlflow:
        registrar_mlflow(resultado)
    return resultado


def registrar_mlflow(resultado: dict) -> None:
    try:
        import mlflow
        from treinar_falha import preparar_mlflow
        preparar_mlflow()
        with mlflow.start_run(run_name="avaliacao_generalizacao_teto"):
            mlflow.set_tag("fase", "avaliacao_generalizacao")
            mlflow.log_params({"parques": len(resultado["sementes"]), "dias": resultado["dias"]})
            x = resultado["resumo"]
            mlflow.log_metrics({"parques_modelo_pr_auc_media": x["modelo_pr_auc"]["media"],
                                "parques_modelo_pr_auc_desvio": x["modelo_pr_auc"]["desvio"],
                                "parques_oraculo_pr_auc_media": x["oraculo_pr_auc"]["media"],
                                "parques_fracao_do_teto_media": x["fracao_do_teto"]["media"]})
            for nome, c in resultado["cenarios"].items():
                mlflow.log_metric(f"cenario_{nome.replace('+', 'mais_')}_fracao_do_teto", c["resumo"]["fracao_do_teto"]["media"])
            mlflow.log_dict(resultado, "avaliacao_generalizacao.json")
    except Exception as erro:
        print(f"MLflow indisponível ({erro}); resultado salvo só no JSON.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Avalia o modelo de falha em parques novos, com o teto do oráculo")
    parser.add_argument("--parques", type=int, default=5)
    parser.add_argument("--sementes-cenario", type=int, default=3)
    parser.add_argument("--sem-mlflow", action="store_true")
    args = parser.parse_args()
    avaliar(args.parques, args.sementes_cenario, usar_mlflow=not args.sem_mlflow)


if __name__ == "__main__":
    main()
