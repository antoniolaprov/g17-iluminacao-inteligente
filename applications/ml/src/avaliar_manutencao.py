"""
A manutenção preditiva funciona? Simulação de políticas de manutenção no parque de luminárias.

Responde à hipótese de sucesso da proposta (funcionalidade 2): "ao implementar um modelo de
manutenção preditiva, conseguiremos antecipar parte das falhas e reduzir o período em que vias
permanecem sem iluminação adequada".

O mesmo parque (mesma semente, mesmo cadastro, mesmo estado inicial) é simulado por um ano com três
políticas, todas com o mesmo reparo depois de uma queima (2 a 10 dias apagada):

    reativa    só conserta o que queima (é como funciona hoje)
    aleatoria  a cada 14 dias, a equipe troca o driver de k luminárias sorteadas
    preditiva  a cada 14 dias, a equipe troca o driver das k luminárias com maior P(falha em 14 dias)
               segundo o modelo em produção

A política aleatória tem exatamente o mesmo esforço da preditiva (k trocas por quinzena). Ela existe
para separar o efeito do MODELO do efeito de simplesmente fazer mais manutenção. A troca preventiva é
feita de dia e devolve uma luminária nova (horas, dano e cintilação zerados; qualidade do lote
sorteada de novo), sem noite apagada.

Métricas: noites de luminária apagada (o "tempo de rua escura"), queimas, noites apagadas em trechos de
prioridade CPTED alta e quantas das trocas pegaram luminárias que já estavam cintilando. Os parques
avaliados usam sementes diferentes da que gerou o treino, ou seja, o modelo é testado em parques que
nunca viu. A comparação é feita em várias sementes e capacidades (k) de equipe.

Uso:
    python applications/ml/src/avaliar_manutencao.py                      # padrão: 3 sementes, k = 5, 10, 20
    python applications/ml/src/avaliar_manutencao.py --sementes 5 --k 10
    (variáveis: MLFLOW_TRACKING_URI; o resultado vai para ml/models/avaliacao_manutencao.json)
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
APLICACOES = RAIZ.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(APLICACOES))
sys.path.insert(0, str(APLICACOES / "simulador"))
from cpted import nivel, score_cpted  # noqa: E402
from parque import ARQ_CALIBRACAO, Parque, carregar_premissas  # noqa: E402
from parque_features import construir_features, features_do_modelo, limpar_telemetria, linhas_para_modelo  # noqa: E402

MODELO = RAIZ / "models" / "modelo_falha.joblib"
SAIDA = RAIZ / "models" / "avaliacao_manutencao.json"
SEMENTES_BASE = 101          # o treino usou a semente 17: aqui só parques que o modelo nunca viu
INTERVALO = 14               # uma rodada de inspeção por quinzena (a janela do modelo)
HISTORICO = 100              # dias registrados antes da 1ª decisão (o atributo mais longo olha 90)
POLITICAS = ("reativa", "aleatoria", "preditiva")


def escala_calibrada() -> dict | float:
    if ARQ_CALIBRACAO.exists():
        return json.loads(ARQ_CALIBRACAO.read_text(encoding="utf-8"))["escala_risco_driver_por_mes"]
    raise SystemExit("Sem calibração do simulador: rode simulador/parque.py gerar primeiro.")


def operando(parque: Parque) -> np.ndarray:
    return parque.apagada_ate <= parque.dia.toordinal()


def trocar(parque: Parque, quais: np.ndarray, rng: np.random.Generator) -> None:
    """Troca preventiva do driver: a luminária volta como nova (e com qualidade de lote sorteada).
    Usa um gerador próprio para não mexer nos sorteios do simulador."""
    if not len(quais):
        return
    p = parque.p
    parque.horas[quais] = parque.horas_ef[quais] = parque.dano[quais] = parque.ciclos[quais] = 0
    parque.cintilando[quais] = False
    n = len(quais)
    parque.qualidade[quais] = rng.lognormal(0, p["driver"]["sigma_latente"], n)
    parque.dissipacao[quais] = rng.lognormal(0, p["temperatura"]["dispersao_dissipacao"], n)
    tem_dps = rng.uniform(size=n) < p["surtos"]["fracao_com_dps"]
    parque.protecao[quais] = np.where(tem_dps, p["surtos"]["protecao_dps"], 0.0)


def escolher(politica: str, parque: Parque, historico: list[pd.DataFrame], k: int, modelo,
             rng: np.random.Generator) -> np.ndarray:
    """Índices (posições no cadastro) das k luminárias que a equipe vai trocar nesta quinzena."""
    candidatas = np.flatnonzero(operando(parque))
    if politica == "aleatoria":
        return rng.choice(candidatas, size=min(k, len(candidatas)), replace=False)
    # preditiva: mesmo cálculo de atributos do pipeline, na telemetria dos últimos HISTORICO dias
    limpo, _ = limpar_telemetria(pd.concat(historico, ignore_index=True))
    df = construir_features(limpo, parque.catalogo)
    ultimo = df.sort_values("data").groupby("id_luminaria").tail(1)
    ultimo = ultimo[linhas_para_modelo(ultimo)]
    prob = pd.Series(modelo.predict_proba(ultimo[features_do_modelo(modelo)])[:, 1], index=ultimo["id_luminaria"])
    posicao = {lum: i for i, lum in enumerate(parque.catalogo["id_luminaria"])}
    ordem = [posicao[lum] for lum in prob.sort_values(ascending=False).index]
    ordem = [i for i in ordem if i in set(candidatas)]
    return np.array(ordem[:k], dtype=int)


def simular(politica: str, semente: int, k: int, dias: int, modelo, escala, eficacia: float = 1.0) -> dict:
    """eficacia: chance de a troca preventiva resolver de verdade. Com 0,7, 3 em cada 10 visitas da
    equipe não resolvem nada (peça errada, defeito em outro lugar), mas contam como esforço gasto."""
    premissas = carregar_premissas({"semente": semente})
    parque = Parque(premissas, escala)
    alta = (nivel(score_cpted(parque.catalogo)) == "alta").to_numpy()
    historico = [parque.simular(HISTORICO)] if politica == "preditiva" else []
    if politica != "preditiva":
        parque.simular(HISTORICO)                       # mesmo ponto de partida das outras políticas
    rng = np.random.default_rng(semente + 1000)
    noites_apagadas = noites_apagadas_alta = queimas = trocas = trocas_cintilando = 0
    dano_trocadas = []
    for dia in range(dias):
        if politica != "reativa" and dia % INTERVALO == 0:
            alvos = escolher(politica, parque, historico, k, modelo, rng)
            trocas += len(alvos)
            trocas_cintilando += int(parque.cintilando[alvos].sum())
            dano_trocadas.extend(parque.dano[alvos].tolist())
            resolveu = rng.uniform(size=len(alvos)) < eficacia
            trocar(parque, alvos[resolveu], rng)
        apagada_antes = parque.apagada_ate > parque.dia.toordinal()
        df = parque.passo()
        queimou = np.zeros(len(parque.catalogo), bool)
        queimou[df.loc[df["falha"] == 1, "id_luminaria"].str[1:].astype(int).to_numpy() - 1] = True
        escura = apagada_antes | queimou                  # noites em que a luminária ficou apagada
        noites_apagadas += int(escura.sum())
        noites_apagadas_alta += int((escura & alta).sum())
        queimas += int(queimou.sum())
        if politica == "preditiva":
            historico.append(df)
            historico = historico[-HISTORICO:]
    return {"politica": politica, "semente": semente, "k": 0 if politica == "reativa" else k, "dias": dias,
            "eficacia": eficacia,
            "noites_apagadas": noites_apagadas, "noites_apagadas_cpted_alta": noites_apagadas_alta,
            "queimas": queimas, "trocas_preventivas": trocas, "trocas_em_cintilantes": trocas_cintilando,
            "dano_medio_trocadas": round(float(np.mean(dano_trocadas)), 4) if dano_trocadas else None}


def resumir(linhas: list[dict]) -> list[dict]:
    df = pd.DataFrame(linhas)
    reativa = df[df["politica"] == "reativa"].set_index("semente")
    resumo = []
    for (politica, k), g in df.groupby(["politica", "k"]):
        g = g.set_index("semente")
        reducao = 100 * (1 - g["noites_apagadas"] / reativa.loc[g.index, "noites_apagadas"])
        reducao_q = 100 * (1 - g["queimas"] / reativa.loc[g.index, "queimas"])
        evitadas = reativa.loc[g.index, "noites_apagadas"] - g["noites_apagadas"]
        resumo.append({
            "politica": politica, "k": int(k), "sementes": len(g),
            "noites_apagadas_media": round(float(g["noites_apagadas"].mean()), 1),
            "queimas_media": round(float(g["queimas"].mean()), 1),
            "noites_apagadas_cpted_alta_media": round(float(g["noites_apagadas_cpted_alta"].mean()), 1),
            "reducao_noites_apagadas_pct": round(float(reducao.mean()), 1),
            "reducao_noites_apagadas_desvio": round(float(reducao.std(ddof=0)), 1),
            "reducao_queimas_pct": round(float(reducao_q.mean()), 1),
            "trocas_preventivas": int(g["trocas_preventivas"].mean()),
            "intervencoes_media": round(float((g["trocas_preventivas"] + g["queimas"]).mean()), 1),
            # eficiência: quantas noites de rua escura cada troca preventiva evitou (mesmo esforço = comparável)
            "noites_evitadas_por_troca": (round(float(evitadas.sum() / g["trocas_preventivas"].sum()), 2)
                                          if g["trocas_preventivas"].sum() else None),
            "pct_trocas_em_cintilantes": round(float(100 * g["trocas_em_cintilantes"].sum()
                                                     / max(g["trocas_preventivas"].sum(), 1)), 1),
        })
    return sorted(resumo, key=lambda r: (r["k"], POLITICAS.index(r["politica"])))


def avaliar(sementes: int = 3, capacidades: tuple[int, ...] = (5, 10, 20), dias: int = 365,
            modelo=None, usar_mlflow: bool = True, salvar: bool = True,
            eficacias: tuple[float, ...] = (0.7, 0.5)) -> dict:
    inicio = time.time()
    modelo = modelo if modelo is not None else joblib.load(MODELO)
    escala = escala_calibrada()
    linhas = []
    for s in range(SEMENTES_BASE, SEMENTES_BASE + sementes):
        reativa = simular("reativa", s, 0, dias, modelo, escala)
        linhas.append(reativa)
        print(f"semente {s} · reativa        : {reativa['noites_apagadas']} noites apagadas, "
              f"{reativa['queimas']} queimas", flush=True)
        for k in capacidades:
            for politica in ("aleatoria", "preditiva"):
                r = simular(politica, s, k, dias, modelo, escala)
                linhas.append(r)
                print(f"semente {s} · {politica:9s} k={k:2d}: {r['noites_apagadas']} noites apagadas, "
                      f"{r['queimas']} queimas", flush=True)
    resumo = resumir(linhas)
    # Sensibilidade: e se a troca preventiva nem sempre resolver? (k = 10, as mesmas sementes)
    sensibilidade = []
    reativas = [l for l in linhas if l["politica"] == "reativa"]
    for e in eficacias:
        extras = []
        for s in range(SEMENTES_BASE, SEMENTES_BASE + sementes):
            for politica in ("aleatoria", "preditiva"):
                extras.append(simular(politica, s, 10, dias, modelo, escala, eficacia=e))
        for r in resumir(reativas + extras):
            if r["politica"] != "reativa":
                sensibilidade.append({"eficacia": e, **r})
                print(f"eficácia {e:.0%} · {r['politica']:9s}: redução de {r['reducao_noites_apagadas_pct']}% "
                      f"(± {r['reducao_noites_apagadas_desvio']}) nas noites apagadas", flush=True)
    principal = next((r for r in resumo if r["politica"] == "preditiva" and r["k"] == 10), resumo[-1])
    controle = next((r for r in resumo if r["politica"] == "aleatoria" and r["k"] == principal["k"]), None)
    resultado = {
        "gerado_em": datetime.now().isoformat(timespec="seconds"), "dias": dias, "intervalo_dias": INTERVALO,
        "sementes": list(range(SEMENTES_BASE, SEMENTES_BASE + sementes)), "capacidades": list(capacidades),
        "luminarias": int(len(Parque(carregar_premissas(), escala).catalogo)),
        "destaque": {
            "k": principal["k"],
            "reducao_noites_apagadas_preditiva_pct": principal["reducao_noites_apagadas_pct"],
            "reducao_noites_apagadas_aleatoria_pct": controle["reducao_noites_apagadas_pct"] if controle else None,
            "reducao_queimas_preditiva_pct": principal["reducao_queimas_pct"],
            "noites_evitadas_por_troca_preditiva": principal["noites_evitadas_por_troca"],
            "noites_evitadas_por_troca_aleatoria": controle["noites_evitadas_por_troca"] if controle else None,
        },
        "resumo": resumo, "sensibilidade_eficacia": sensibilidade, "execucoes": linhas,
    }
    print("\nResumo (média das sementes; redução em relação à manutenção reativa):")
    print(pd.DataFrame(resumo)[["politica", "k", "noites_apagadas_media", "reducao_noites_apagadas_pct",
                                "reducao_noites_apagadas_desvio", "queimas_media", "reducao_queimas_pct",
                                "pct_trocas_em_cintilantes"]].to_string(index=False))
    print(f"Tempo: {time.time() - inicio:.0f} s")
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
        with mlflow.start_run(run_name="avaliacao_politicas_manutencao"):
            mlflow.set_tag("fase", "avaliacao_operacional")
            mlflow.log_params({"dias": resultado["dias"], "sementes": len(resultado["sementes"]),
                               "capacidades": ",".join(map(str, resultado["capacidades"]))})
            for r in resultado["resumo"]:
                if r["politica"] != "reativa":
                    mlflow.log_metric(f"reducao_noites_{r['politica']}_k{r['k']}", r["reducao_noites_apagadas_pct"])
            mlflow.log_dict(resultado, "avaliacao_manutencao.json")
    except Exception as erro:            # MLflow fora do ar não invalida a avaliação
        print(f"MLflow indisponível ({erro}); resultado salvo só no JSON.")


def refazer_resumo() -> dict:
    """Recalcula resumo e destaque a partir das execuções já salvas no JSON (sem simular de novo)."""
    resultado = json.loads(SAIDA.read_text(encoding="utf-8"))
    resumo = resumir(resultado["execucoes"])
    principal = next(r for r in resumo if r["politica"] == "preditiva" and r["k"] == 10)
    controle = next(r for r in resumo if r["politica"] == "aleatoria" and r["k"] == 10)
    resultado["resumo"] = resumo
    resultado["destaque"] = {
        "k": 10, "reducao_noites_apagadas_preditiva_pct": principal["reducao_noites_apagadas_pct"],
        "reducao_noites_apagadas_aleatoria_pct": controle["reducao_noites_apagadas_pct"],
        "reducao_queimas_preditiva_pct": principal["reducao_queimas_pct"],
        "noites_evitadas_por_troca_preditiva": principal["noites_evitadas_por_troca"],
        "noites_evitadas_por_troca_aleatoria": controle["noites_evitadas_por_troca"],
    }
    temporario = SAIDA.with_name(SAIDA.name + ".tmp")
    temporario.write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temporario, SAIDA)
    return resultado


def main() -> None:
    parser = argparse.ArgumentParser(description="Compara manutenção reativa, aleatória e preditiva no parque simulado")
    parser.add_argument("--sementes", type=int, default=3)
    parser.add_argument("--k", type=int, nargs="+", default=[5, 10, 20], help="trocas preventivas por quinzena")
    parser.add_argument("--dias", type=int, default=365)
    parser.add_argument("--sem-mlflow", action="store_true")
    parser.add_argument("--so-resumo", action="store_true", help="refaz o resumo das execuções já salvas")
    parser.add_argument("--eficacias", type=float, nargs="*", default=[0.7, 0.5],
                        help="eficácias da troca preventiva para a análise de sensibilidade (k = 10)")
    args = parser.parse_args()
    if args.so_resumo:
        print(json.dumps(refazer_resumo()["destaque"], ensure_ascii=False, indent=2))
        return
    avaliar(args.sementes, tuple(args.k), args.dias, usar_mlflow=not args.sem_mlflow, eficacias=tuple(args.eficacias))


if __name__ == "__main__":
    main()
