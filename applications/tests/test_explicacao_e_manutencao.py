"""Explicação das previsões (por que cada luminária está em risco) e a simulação que compara
manutenção reativa, aleatória e preditiva."""

import numpy as np
import pytest
import xgboost as xgb
from sklearn.calibration import CalibratedClassifierCV
from sklearn.frozen import FrozenEstimator
from xgboost import XGBClassifier

from parque_features import FEATURES, construir_features, limpar_telemetria, linhas_para_modelo, rotular


@pytest.fixture(scope="module")
def dados_e_modelo(parque_pequeno):
    catalogo, tel = parque_pequeno
    limpo, _ = limpar_telemetria(tel)
    df = rotular(construir_features(limpo, catalogo))
    df = df[linhas_para_modelo(df)].reset_index(drop=True)
    base = XGBClassifier(n_estimators=40, max_depth=3, random_state=17).fit(df[FEATURES], df["y"])
    calibrado = CalibratedClassifierCV(FrozenEstimator(base), method="sigmoid").fit(df[FEATURES], df["y"])
    return df, base, calibrado


# ---------------- explicação ----------------
def test_contribuicoes_somam_a_saida_do_modelo(dados_e_modelo):
    from explicar_falha import contribuicoes, modelo_base
    df, base, calibrado = dados_e_modelo
    amostra = df.sample(20, random_state=1)
    c, b, escala = contribuicoes(calibrado, amostra)
    assert modelo_base(calibrado) is base
    margem = base.get_booster().predict(xgb.DMatrix(amostra[FEATURES]), output_margin=True)
    assert escala == "log-odds"
    np.testing.assert_allclose(c.sum(axis=1) + b, margem, atol=1e-4)


def test_explicacao_tem_fatores_ordenados_e_texto(dados_e_modelo):
    from explicar_falha import explicar
    df, _, calibrado = dados_e_modelo
    risco = calibrado.predict_proba(df[FEATURES])[:, 1]
    alto = df.iloc[[int(np.argmax(risco))]]
    e = explicar(calibrado, alto)[0]
    assert 0 <= e["prob_falha_14d"] <= 1 and e["id_luminaria"] == alto["id_luminaria"].iloc[0]
    contribs = [f["contribuicao"] for f in e["aumentam"]]
    assert contribs == sorted(contribs, reverse=True) and all(c > 0 for c in contribs)
    assert all(f["contribuicao"] < 0 for f in e["reduzem"])
    assert len(e["aumentam"]) <= 3 and e["resumo"]
    # mês do ano entra como um fator só, e os textos não usam ponto decimal
    atributos = {f["atributo"] for f in e["aumentam"] + e["reduzem"]}
    assert not atributos & {"mes_sin", "mes_cos"}


def test_formato_brasileiro_dos_numeros():
    from explicar_falha import TEXTOS, num
    assert num(1234.5) == "1.234,5" and num(-1.25, 2, True) == "-1,25" and num(3, 0, True) == "+3"
    assert TEXTOS["carga_rel_7d"](1.05) .startswith("consumo +5,0%")


def test_explicacao_do_random_forest():
    from sklearn.ensemble import RandomForestClassifier
    from explicar_falha import contribuicoes
    rng = np.random.default_rng(0)
    import pandas as pd
    X = pd.DataFrame(rng.normal(size=(200, len(FEATURES))), columns=FEATURES)
    y = (X["ripple_7d"] > 0.5).astype(int)
    rf = RandomForestClassifier(n_estimators=10, max_depth=4, random_state=0).fit(X, y)
    c, b, escala = contribuicoes(rf, X.head(5))
    np.testing.assert_allclose(c.sum(axis=1) + b, rf.predict_proba(X.head(5))[:, 1], atol=1e-6)
    assert escala == "probabilidade"
    assert np.abs(c[:, FEATURES.index("ripple_7d")]).mean() > np.abs(c).mean()


# ---------------- simulação de políticas ----------------
def test_troca_preventiva_devolve_luminaria_nova():
    from avaliar_manutencao import trocar
    from parque import Parque, carregar_premissas
    parque = Parque(carregar_premissas({"luminarias": 60, "luminarias_minimo_por_bairro": 3}), 10.0)
    parque.dano[:5], parque.cintilando[:5], parque.horas[:5] = 0.9, True, 30000
    trocar(parque, np.arange(5), np.random.default_rng(1))
    assert (parque.dano[:5] == 0).all() and not parque.cintilando[:5].any() and (parque.horas[:5] == 0).all()
    assert (parque.horas[5:] > 0).any(), "só as escolhidas são trocadas"


def test_politicas_tem_o_mesmo_esforco_e_ponto_de_partida(dados_e_modelo, monkeypatch):
    import avaliar_manutencao as A
    _, _, calibrado = dados_e_modelo
    monkeypatch.setattr(A, "HISTORICO", 40)
    escala = A.escala_calibrada()
    r = {p: A.simular(p, 101, 5, 28, calibrado, escala) for p in A.POLITICAS}
    assert r["reativa"]["trocas_preventivas"] == 0
    assert r["aleatoria"]["trocas_preventivas"] == r["preditiva"]["trocas_preventivas"] == 5 * 2   # 2 quinzenas
    for x in r.values():
        assert x["noites_apagadas"] >= x["queimas"] >= 0


def test_resumo_calcula_reducao_e_eficiencia():
    from avaliar_manutencao import resumir
    linhas = [
        {"politica": "reativa", "semente": 1, "k": 0, "noites_apagadas": 100, "noites_apagadas_cpted_alta": 10,
         "queimas": 20, "trocas_preventivas": 0, "trocas_em_cintilantes": 0},
        {"politica": "aleatoria", "semente": 1, "k": 10, "noites_apagadas": 90, "noites_apagadas_cpted_alta": 9,
         "queimas": 18, "trocas_preventivas": 20, "trocas_em_cintilantes": 2},
        {"politica": "preditiva", "semente": 1, "k": 10, "noites_apagadas": 50, "noites_apagadas_cpted_alta": 5,
         "queimas": 10, "trocas_preventivas": 20, "trocas_em_cintilantes": 15},
    ]
    resumo = {(r["politica"], r["k"]): r for r in resumir(linhas)}
    assert resumo[("preditiva", 10)]["reducao_noites_apagadas_pct"] == 50.0
    assert resumo[("preditiva", 10)]["noites_evitadas_por_troca"] == 2.5
    assert resumo[("aleatoria", 10)]["noites_evitadas_por_troca"] == 0.5
    assert resumo[("preditiva", 10)]["pct_trocas_em_cintilantes"] == 75.0


# ---------------- modelo salvo x atributos do código ----------------
def test_previsao_usa_os_atributos_do_modelo_mesmo_se_o_codigo_mudar(dados_e_modelo):
    """Se FEATURES ganhar um atributo novo e o modelo salvo ainda for o antigo, prever e explicar
    continuam funcionando com os atributos com que o modelo foi treinado (até o retreino)."""
    from explicar_falha import explicar
    from parque_features import features_do_modelo
    df, _, _ = dados_e_modelo
    antigos = FEATURES[:-2]
    velho = XGBClassifier(n_estimators=20, max_depth=3, random_state=17).fit(df[antigos], df["y"])
    calibrado = CalibratedClassifierCV(FrozenEstimator(velho), method="sigmoid").fit(df[antigos], df["y"])
    assert features_do_modelo(calibrado) == antigos
    linhas = df.head(3)                       # tem todos os atributos atuais, inclusive os novos
    assert len(explicar(calibrado, linhas)) == 3


def test_modelo_salvo_foi_treinado_com_os_atributos_atuais():
    """Quem mudar FEATURES em parque_features.py precisa retreinar o modelo:
    docker compose run --rm --no-deps pipeline python ml/src/treinar_falha.py"""
    import json
    from pathlib import Path
    meta = json.loads((Path(__file__).resolve().parents[1] / "ml" / "models" / "metadados_falha.json").read_text(encoding="utf-8"))
    assert meta["features"] == FEATURES, (
        "O modelo salvo (ml/models/modelo_falha.joblib) foi treinado com outros atributos. "
        "Retreine com: docker compose run --rm --no-deps pipeline python ml/src/treinar_falha.py")


# ---------------- oráculo, parques novos e troca imperfeita (09/12) ----------------
def test_risco_oculto_nao_muda_a_telemetria():
    """Guardar o risco verdadeiro não pode mexer nos sorteios: a telemetria tem que ser a mesma."""
    from parque import Parque, carregar_premissas
    p = carregar_premissas({"luminarias": 30, "luminarias_minimo_por_bairro": 1})
    parque = Parque(p, 10.0)
    df = parque.passo()
    assert parque.risco_oculto.shape == (30,)
    validos = parque.risco_oculto[~np.isnan(parque.risco_oculto)]
    assert ((validos >= 0) & (validos <= 1)).all()
    import pandas as pd
    pd.testing.assert_frame_equal(df, Parque(p, 10.0).passo())


def test_avaliacao_em_parque_novo_tem_oraculo_e_fracao_do_teto(dados_e_modelo, monkeypatch):
    import avaliar_generalizacao as G
    _, _, calibrado = dados_e_modelo
    monkeypatch.setattr(G, "HISTORICO", 40)
    dados = G.preparar(*G.simular(201, dias=120, luminarias=60))
    r = G.medir(dados, calibrado, 201)
    assert {"modelo", "oraculo", "regra_horas_acumuladas", "aleatorio"} <= set(r)
    assert 0 <= r["oraculo"]["pr_auc"] <= 1 and r["positivos"] > 0
    if r["fracao_do_teto"] is not None:
        assert r["fracao_do_teto"] < 2


def test_troca_que_nao_resolve_conta_como_esforco(dados_e_modelo, monkeypatch):
    import avaliar_manutencao as A
    _, _, calibrado = dados_e_modelo
    monkeypatch.setattr(A, "HISTORICO", 40)
    escala = A.escala_calibrada()
    nunca = A.simular("aleatoria", 101, 5, 28, calibrado, escala, eficacia=0.0)
    reativa = A.simular("reativa", 101, 0, 28, calibrado, escala)
    assert nunca["trocas_preventivas"] == 10 and nunca["eficacia"] == 0.0
    # sem nenhuma troca resolvendo, o parque evolui igual ao da manutenção reativa
    assert nunca["noites_apagadas"] == reativa["noites_apagadas"]
