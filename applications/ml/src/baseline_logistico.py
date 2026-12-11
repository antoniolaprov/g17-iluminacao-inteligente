"""Baseline de modelo para a falha em 14 dias: regressão logística (entregável 3 da rubrica de ML).

Além dos baselines de regra da proposta (horas acumuladas, temperatura) e do aleatório estratificado,
este script treina o baseline "clássico" que a rubrica cita: uma regressão logística com os mesmos
28 atributos, padronizados (StandardScaler) e com peso maior para a classe rara (class_weight).

Por que a regressão logística: é o classificador linear mais simples que devolve uma probabilidade,
é fácil de interpretar (um coeficiente por atributo) e mostra quanto se ganha com modelos não lineares
(Random Forest, XGBoost). Usa a mesma divisão temporal 70/15/15 com intervalo de 14 dias do modelo
principal, então as métricas são comparáveis.

Também gera as visualizações que faltavam no relatório: curvas ROC (regressão logística × regra ×
modelo em produção) e matrizes de confusão no limiar de F1 escolhido na validação. Tudo vai para o
MLflow (experimento falha_14d, run "baseline_regressao_logistica") e para
ml/models/baseline_logistico.json.

    python ml/src/baseline_logistico.py
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, confusion_matrix, roc_curve, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parent))
import treinar_falha as T  # noqa: E402
from parque_features import FEATURES  # noqa: E402

SAIDA = T.RAIZ / "models" / "baseline_logistico.json"


def criar_logistica() -> object:
    return make_pipeline(StandardScaler(),
                         LogisticRegression(class_weight="balanced", max_iter=2000, C=1.0))


def treinar_logistica(treino: pd.DataFrame, validacao: pd.DataFrame, teste: pd.DataFrame) -> dict:
    """Treina na amostra do treino, escolhe o limiar de F1 na validação e mede validação e teste."""
    amostra = T.amostrar(treino)
    modelo = criar_logistica().fit(amostra[FEATURES], amostra["y"])
    p_val = modelo.predict_proba(validacao[FEATURES])[:, 1]
    p_teste = modelo.predict_proba(teste[FEATURES])[:, 1]
    limiar = T.limiar_f1(validacao["y"].to_numpy(), p_val)
    metricas = {**T.medir(validacao, p_val, "val", limiar), **T.medir(teste, p_teste, "teste", limiar)}
    coef = pd.Series(modelo[-1].coef_[0], index=FEATURES).sort_values(key=np.abs, ascending=False)
    return {"modelo": modelo, "p_teste": p_teste, "limiar": float(limiar), "metricas": metricas,
            "coeficientes": coef.round(4).to_dict()}


def matriz(y: np.ndarray, prob: np.ndarray, limiar: float) -> dict:
    tn, fp, fn, tp = confusion_matrix(y, prob >= limiar, labels=[0, 1]).ravel()
    return {"limiar": round(float(limiar), 4), "vp": int(tp), "fp": int(fp), "fn": int(fn), "vn": int(tn)}


def graficos(y: np.ndarray, curvas: dict, matrizes: dict, pasta: Path) -> list[Path]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    arquivos = []
    fig, ax = plt.subplots(figsize=(6, 5))
    for nome, prob in curvas.items():
        fpr, tpr, _ = roc_curve(y, prob)
        ax.plot(fpr, tpr, label=f"{nome} (ROC-AUC {roc_auc_score(y, prob):.3f})")
    ax.plot([0, 1], [0, 1], "--", color="gray", label="aleatório (0.500)")
    ax.set_xlabel("taxa de falsos positivos"); ax.set_ylabel("taxa de verdadeiros positivos (recall)")
    ax.set_title("Curva ROC (teste)"); ax.legend(fontsize=8); fig.tight_layout()
    arquivos.append(pasta / "curva_roc_teste.png"); fig.savefig(arquivos[-1], dpi=120); plt.close(fig)

    fig, eixos = plt.subplots(1, len(matrizes), figsize=(5 * len(matrizes), 4.2))
    for ax, (nome, m) in zip(np.atleast_1d(eixos), matrizes.items()):
        tabela = np.array([[m["vn"], m["fp"]], [m["fn"], m["vp"]]])
        ax.imshow(tabela, cmap="Blues")
        for (i, j), v in np.ndenumerate(tabela):
            ax.text(j, i, f"{v:,}".replace(",", "."), ha="center", va="center",
                    color="white" if v > tabela.max() / 2 else "black")
        ax.set_xticks([0, 1], ["prevê: não falha", "prevê: falha"])
        ax.set_yticks([0, 1], ["real: não falhou", "real: falhou"])
        ax.set_title(f"{nome}\n(limiar {m['limiar']})", fontsize=10)
    fig.suptitle("Matriz de confusão no teste (limiar de F1 escolhido na validação)")
    fig.tight_layout()
    arquivos.append(pasta / "matriz_confusao_teste.png"); fig.savefig(arquivos[-1], dpi=120); plt.close(fig)
    return arquivos


def avaliar(treino: pd.DataFrame, validacao: pd.DataFrame, teste: pd.DataFrame) -> tuple[dict, dict]:
    """Regressão logística + comparação com a regra e com o modelo em produção, no mesmo teste."""
    log = treinar_logistica(treino, validacao, teste)
    y = teste["y"].to_numpy()
    meta = json.loads(T.METADADOS.read_text(encoding="utf-8"))
    p_modelo = joblib.load(T.MODELO).predict_proba(teste[FEATURES])[:, 1]
    p_regra = T.RegraSimples("horas_acumuladas").fit(treino[FEATURES]).predict_proba(teste[FEATURES])[:, 1]
    curvas = {"modelo em produção (XGBoost calibrado)": p_modelo,
              "baseline: regressão logística": log["p_teste"],
              "baseline: regra de horas acumuladas": p_regra}
    matrizes = {"XGBoost calibrado": matriz(y, p_modelo, meta["limiar_f1"]),
                "Regressão logística": matriz(y, log["p_teste"], log["limiar"])}
    resultado = {
        "gerado_em": datetime.now().isoformat(timespec="seconds"),
        "modelo": "regressao_logistica (StandardScaler + LogisticRegression, class_weight=balanced)",
        "limiar_f1": round(log["limiar"], 4),
        "metricas": {k: round(v, 4) for k, v in log["metricas"].items()},
        # todos medidos aqui, no MESMO teste (o aleatório estratificado tem PR-AUC = taxa de positivos)
        "comparacao_teste_pr_auc": {
            "xgboost_calibrado": round(float(average_precision_score(y, p_modelo)), 4),
            "regressao_logistica": round(log["metricas"]["teste_pr_auc"], 4),
            "regra_horas_acumuladas": round(float(average_precision_score(y, p_regra)), 4),
            "aleatorio_estratificado": round(float(y.mean()), 4),
        },
        "comparacao_validacao_pr_auc": {
            "xgboost_calibrado": meta["metricas"][f"{meta['modelo']}_calibrado"]["val_pr_auc"],
            "regressao_logistica": round(log["metricas"]["val_pr_auc"], 4),
            "regra_horas_acumuladas": meta["metricas"]["regra_horas_acumuladas"]["val_pr_auc"],
        },
        "comparacao_teste_roc_auc": {nome: round(float(roc_auc_score(y, p)), 4) for nome, p in curvas.items()},
        "matrizes_confusao_teste": matrizes,
        "coeficientes_top10": dict(list(log["coeficientes"].items())[:10]),
    }
    return resultado, {"y": y, "curvas": curvas, "matrizes": matrizes, "modelo": log["modelo"]}


def dividir_como_producao(df: pd.DataFrame) -> dict:
    """Usa as MESMAS datas de treino/validação/teste do modelo em produção (metadados_falha.json).
    Com o parque rodando, o banco ganha dias novos e o T.dividir mudaria os cortes; assim a
    comparação com o modelo principal fica no mesmo período de teste."""
    periodos = json.loads(T.METADADOS.read_text(encoding="utf-8")).get("periodos")
    if not periodos:
        return T.dividir(df)
    completo = df["rotulo_completo"]
    return {nome: df[(df["data"] >= pd.Timestamp(ini)) & (df["data"] <= pd.Timestamp(fim)) & completo]
            for nome, (ini, fim, *_resto) in periodos.items()}


def main() -> None:
    catalogo, telemetria, origem = T.carregar_dados()
    df, _ = T.preparar(catalogo, telemetria)
    partes = dividir_como_producao(df)
    resultado, extras = avaliar(partes["treino"], partes["validacao"], partes["teste"])
    resultado["origem_dados"] = origem
    T.salvar_atomico(SAIDA, lambda p: p.write_text(json.dumps(resultado, ensure_ascii=False, indent=2),
                                                    encoding="utf-8"))
    print(json.dumps(resultado["comparacao_teste_pr_auc"], indent=2))
    print(json.dumps(resultado["matrizes_confusao_teste"], indent=2))
    # os gráficos ficam também no repositório (o notebook 03 os mostra sem precisar retreinar)
    pngs = graficos(extras["y"], extras["curvas"], extras["matrizes"], T.RAIZ / "models")

    if os.getenv("MLFLOW_TRACKING_URI"):
        import mlflow
        T.preparar_mlflow()
        with mlflow.start_run(run_name="baseline_regressao_logistica"):
            mlflow.set_tag("fase", "baseline_modelo")
            mlflow.log_params({"modelo": "regressao_logistica", "padronizacao": "StandardScaler",
                               "class_weight": "balanced", "C": 1.0, "limiar_f1": resultado["limiar_f1"],
                               "divisao": "temporal 70/15/15 com intervalo de 14 dias"})
            mlflow.log_metrics(resultado["metricas"])
            for nome, valor in resultado["comparacao_teste_roc_auc"].items():
                mlflow.log_metric("roc_auc_teste__" + nome.split(":")[-1].strip().split(" (")[0].replace(" ", "_"), valor)
            for f in pngs:
                mlflow.log_artifact(str(f))
            mlflow.log_dict(resultado, "baseline_logistico.json")
            argumentos = {}
            try:
                import skops.io as sio
                argumentos["skops_trusted_types"] = sio.get_untrusted_types(data=sio.dumps(extras["modelo"]))
            except Exception:
                pass
            try:
                mlflow.sklearn.log_model(extras["modelo"], name="modelo", **argumentos)
            except Exception as erro:   # o modelo salvo é um extra: gráficos e métricas já foram registrados
                print(f"aviso: modelo não salvo no MLflow ({erro})")
        print("registrado no MLflow (experimento falha_14d, run baseline_regressao_logistica)")


if __name__ == "__main__":
    main()
