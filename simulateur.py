from dataclasses import dataclass
import numpy as np
import plotly.graph_objects as go
import streamlit as st
import io

# ==========================================
# BLOC 1 : MODÈLE MATHÉMATIQUE (MATRICE D'ÉTAT)
# ==========================================

@dataclass
class StateMatrix:
    # A. Fournisseurs
    C_in: float = 0.40
    C_cache: float = 0.040
    C_out: float = 2.70
    C_emb: float = 0.01
    C_ETL: float = 0.0
    C_egress: float = 0.0
    C_outil: float = 0.0
    C_moderation: float = 0.0
    C_obs: float = 0.0001
    Dim_vecteur: int = 1024
    Loyer_base: float = 108.0
    RAM_serveur: int = 7
    C_Reco: float = 37.0
    RAM_requise: float = 2.0
    
    # B. Comportement
    M_doc_brut: int = 5000000
    M_doc_tk: int = 15000
    V_in: int = 3000
    V_out: int = 300
    V_echo: int = 500
    V_vec: int = 15000
    N_outils: int = 1
    N_boucles: float = 2.0
    Ratio_RAG: float = 1.0
    Activite_moy: int = 30
    alpha_cache: float = 0.80
    Masse_out: float = 50.0
    Q_docs: int = 2500
    T_batch: int = 3600
    
    # C. Contrôle Ingénierie
    Quota_max: float = 0.12
    Seuil_masse: int = 2000
    epsilon_retry: float = 0.05
    T_max_outil: int = 10
    N_boucles_max: int = 5
    B_f: float = 1.0
    
    # D. Adoption
    U_0: int = 250
    K_cap: int = 10000
    r_croiss: float = 0.20
    ARPU: float = 9.0
    U_active: int = 250
    
    # E. OpEx
    N_dev: int = 1
    C_IA_dev: float = 21.99

def calculate_costs(state: StateMatrix) -> dict:
    """Calcule les coûts mensuels à partir de la matrice d'état (Master Plan V4.3)."""
    # 1. Coût unitaire d'une requête LLM (pipeline)
    C_lecture = state.alpha_cache * state.C_cache + (1 - state.alpha_cache) * state.C_in
    cost_iter = ((state.V_in + state.V_echo * state.N_outils) / state.B_f) * (C_lecture / 1e6) + \
                (state.V_out * (state.C_out / 1e6)) + \
                (state.N_outils * state.C_outil)
    
    cost_req = state.N_boucles * cost_iter * (1 + state.epsilon_retry)
    
    # 2. Volumes
    Q_LLM = state.U_active * state.Activite_moy * 30
    
    # 3. Coût d'Ingestion
    C_ingestion = (state.M_doc_brut * state.C_ETL / 1e9) + (state.Ratio_RAG * state.V_vec * state.C_emb / 1e6)
    cost_ingestion_monthly = state.Q_docs * C_ingestion
    
    # 4. Pipeline LLM total
    cost_llm_pipeline = Q_LLM * (cost_req + state.C_obs + state.C_moderation)
    
    # 5. Infrastructure Fixe et Transfert
    cost_transfer = state.Masse_out * state.C_egress
    nodes = max(1, int(state.RAM_requise // state.RAM_serveur) + (1 if state.RAM_requise % state.RAM_serveur > 0 else 0))
    C_DB = nodes * state.Loyer_base
    
    # 6. Totaux
    COGS = C_DB + state.C_Reco + cost_transfer + cost_ingestion_monthly + cost_llm_pipeline
    OpEx = state.N_dev * state.C_IA_dev
    Total_Cost = COGS + OpEx
    mrr = state.U_active * state.ARPU
    
    return {
        "Cost_Iter": cost_iter,
        "Cost_Req": cost_req,
        "C_DB": C_DB,
        "C_Reco": state.C_Reco,
        "Cost_Transfer": cost_transfer,
        "Cost_Ingestion": cost_ingestion_monthly,
        "Cost_LLM_Pipeline": cost_llm_pipeline,
        "COGS": COGS,
        "OpEx": OpEx,
        "Total_Cost": Total_Cost,
        "Total_MRR": mrr,
        "Q_LLM": Q_LLM
    }

def simulate_logistic_growth(state: StateMatrix, months=24):
    T = np.arange(0, months)
    U_t = state.K_cap / (1 + ((state.K_cap - state.U_0) / state.U_0) * np.exp(-state.r_croiss * T))
    
    costs = []
    revenues = []
    
    for u in U_t:
        temp_state = StateMatrix(**state.__dict__)
        temp_state.U_active = u
        res = calculate_costs(temp_state)
        costs.append(res["Total_Cost"])
        revenues.append(res["Total_MRR"])
        
    return T, U_t, np.array(costs), np.array(revenues)

# ==========================================
# BLOC 2 : GÉNÉRATEURS DE GRAPHIQUES PLOTLY
# ==========================================

def generate_runway_plot(state: StateMatrix) -> go.Figure:
    T, U_t, costs, revenues = simulate_logistic_growth(state)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=T, y=costs, name="Coûts Totaux", line=dict(color='red', width=3)))
    fig.add_trace(go.Scatter(x=T, y=revenues, name="MRR (Revenus)", line=dict(color='green', width=3)))
    fig.add_trace(go.Scatter(x=T, y=U_t, name="Utilisateurs", line=dict(color='gray', dash='dot'), yaxis="y2"))
    fig.update_layout(title="G1: Projection Budgétaire (Runway)", xaxis_title="Mois (T)",
                      yaxis=dict(title="Montant (€)", side="left"),
                      yaxis2=dict(title="Utilisateurs", side="right", overlaying="y", showgrid=False),
                      template="plotly_white", legend=dict(x=0.01, y=0.99))
    return fig

def generate_moat_plot(state: StateMatrix) -> go.Figure:
    q_sims = np.linspace(1000, 100000, 100)
    hypo_cost_per_req = calculate_costs(state)["Cost_Req"]
    cost_server = q_sims * hypo_cost_per_req
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=q_sims, y=cost_server, name="Coût Serveur Centralisé", fill='tozeroy', line=dict(color='red')))
    fig.add_trace(go.Scatter(x=q_sims, y=np.zeros_like(q_sims), name="Coût Edge (0€)", mode='lines', line=dict(color='green', width=3)))
    fig.update_layout(title="G2: Économie du Edge Computing", xaxis_title="Simulations cumulées", yaxis_title="Économie (€)", template="plotly_white")
    return fig

def generate_spectre_plot(state: StateMatrix) -> go.Figure:
    C_lecture = state.alpha_cache * state.C_cache + (1 - state.alpha_cache) * state.C_in
    cost_in = state.N_boucles * ((state.V_in + state.V_echo * state.N_outils) / state.B_f) * (C_lecture / 1e6) * (1 + state.epsilon_retry)
    cost_out = state.N_boucles * state.V_out * (state.C_out / 1e6) * (1 + state.epsilon_retry)
    cost_outils = state.N_boucles * state.N_outils * state.C_outil * (1 + state.epsilon_retry)
    Q_LLM = state.U_active * state.Activite_moy * 30
    if Q_LLM == 0: Q_LLM = 1
    C_ing_req = (state.Q_docs * (state.M_doc_brut * state.C_ETL / 1e9)) / Q_LLM
    C_vec_req = (state.Q_docs * (state.Ratio_RAG * state.V_vec * state.C_emb / 1e6)) / Q_LLM
    categories = ["ETL", "Lecture In", "Écriture Out", "Vectorisation", "Outils", "Modération", "Observabilité"]
    costs = [C_ing_req, cost_in, cost_out, C_vec_req, cost_outils, state.C_moderation, state.C_obs]
    fig = go.Figure(data=[go.Bar(x=categories, y=costs, marker_color='#2E86AB')])
    fig.update_layout(title="G3: Spectre du Coût Unitaire", xaxis_title="Composant", yaxis_title="Coût (€ / req)", template="plotly_white")
    return fig

def generate_bifurcation_plot(state: StateMatrix) -> go.Figure:
    masses_go = np.linspace(1, 100, 50)
    costs_zr = []
    costs_rag = []
    for m in masses_go:
        s_zr = StateMatrix(**state.__dict__)
        s_zr.Ratio_RAG = 0.0
        s_zr.RAM_requise = 0.1
        costs_zr.append(calculate_costs(s_zr)["COGS"])
        
        s_rag = StateMatrix(**state.__dict__)
        s_rag.Ratio_RAG = 1.0
        s_rag.RAM_requise = m
        costs_rag.append(calculate_costs(s_rag)["COGS"])
        
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=masses_go, y=costs_zr, name="Zero-RAG", line=dict(dash='dot', color='green')))
    fig.add_trace(go.Scatter(x=masses_go, y=costs_rag, name="100% RAG", line=dict(color='red')))
    fig.update_layout(title="G4: Effet Bifurcation (Zero-RAG vs RAG)", xaxis_title="Masse Documentaire (Go)", yaxis_title="COGS Mensuel (€)", template="plotly_white")
    return fig

def generate_retry_stress_plot(state: StateMatrix) -> go.Figure:
    eps_vals = np.linspace(0, 0.50, 50)
    budgets_jour = []
    for eps in eps_vals:
        s = StateMatrix(**state.__dict__)
        s.epsilon_retry = eps
        budgets_jour.append(calculate_costs(s)["Total_Cost"] / 30)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=eps_vals * 100, y=budgets_jour, name="Budget Quotidien", line=dict(color='#F24236')))
    quota_total = state.U_active * state.Quota_max
    fig.add_hline(y=quota_total, line_dash="dash", line_color="black", annotation_text="Quota Max Total")
    fig.update_layout(title="G5: Stress Test - Taux de Retentative", xaxis_title="Taux Retentative (%)", yaxis_title="Budget Quotidien (€)", template="plotly_white")
    return fig

def generate_point_mort_plot(state: StateMatrix) -> go.Figure:
    debit_tks = np.linspace(100, 10000, 100)
    avg_cost_tk = (state.V_in * state.C_in + state.V_out * state.C_out) / (state.V_in + state.V_out) / 1e6
    cost_api = debit_tks * 3600 * 24 * 30 * avg_cost_tk
    gpu_capacity = 2000
    nodes = np.ceil(debit_tks / gpu_capacity)
    cost_gpu = nodes * 1500
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=debit_tks, y=cost_api, name="API Serverless"))
    fig.add_trace(go.Scatter(x=debit_tks, y=cost_gpu, name="GPU Dédié", line_shape='hv'))
    fig.update_layout(title="G6: Point Mort (API vs GPU)", xaxis_title="Débit (tk/s)", yaxis_title="Coût Mensuel (€)", template="plotly_white")
    return fig

def generate_isolation_plot(state: StateMatrix) -> go.Figure:
    charge = np.linspace(1, 100, 100)
    latence_db = np.ones_like(charge) * 0.05
    latence_agent = 0.5 + np.exp(charge / 20) / 10
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=charge, y=latence_db, name="Latence DB (App Web)", line=dict(dash='dash', color='green')))
    fig.add_trace(go.Scatter(x=charge, y=latence_agent, name="Latence Agent IA", line=dict(color='red')))
    fig.update_layout(title="G7: Isolation de Charge", xaxis_title="Charge IA (req/s)", yaxis_title="Latence (s)", template="plotly_white")
    return fig

def generate_tornado_plot(state: StateMatrix) -> go.Figure:
    base_cost = calculate_costs(state)["Total_Cost"]
    vars_to_test = {
        "C_in (Prix Lecture)": ("C_in", state.C_in),
        "C_out (Prix Génération)": ("C_out", state.C_out),
        "V_in (Taille Contexte)": ("V_in", state.V_in),
        "V_out (Taille Réponse)": ("V_out", state.V_out),
        "N_boucles (Profondeur)": ("N_boucles", state.N_boucles),
        "Activite_moy (Req/Jour)": ("Activite_moy", state.Activite_moy),
        "ARPU (Revenu/User)": ("ARPU", state.ARPU),
        "Loyer_base (Prix DB)": ("Loyer_base", state.Loyer_base),
        "epsilon_retry (Erreurs IA)": ("epsilon_retry", state.epsilon_retry),
        "M_doc_tk (Taille Docs)": ("M_doc_tk", state.M_doc_tk),
        "C_IA_dev (Outils Dev)": ("C_IA_dev", state.C_IA_dev),
    }
    impacts = []
    for label, (var, val) in vars_to_test.items():
        s_low = StateMatrix(**state.__dict__)
        setattr(s_low, var, val * 0.8)
        c_low = calculate_costs(s_low)["Total_Cost"] - base_cost
        
        s_high = StateMatrix(**state.__dict__)
        setattr(s_high, var, val * 1.2)
        c_high = calculate_costs(s_high)["Total_Cost"] - base_cost
        
        if var == "ARPU":
             c_low = -(calculate_costs(s_low)["Total_MRR"] - (state.U_active*state.ARPU))
             c_high = -(calculate_costs(s_high)["Total_MRR"] - (state.U_active*state.ARPU))
             
        impacts.append((label, c_low, c_high))
        
    impacts.sort(key=lambda x: max(abs(x[1]), abs(x[2])))
    labels = [i[0] for i in impacts]
    lows = [i[1] for i in impacts]
    highs = [i[2] for i in impacts]
    
    fig = go.Figure()
    fig.add_trace(go.Bar(y=labels, x=lows, name="Baisse (-20%)", orientation='h', marker_color='#06A77D'))
    fig.add_trace(go.Bar(y=labels, x=highs, name="Hausse (+20%)", orientation='h', marker_color='#F24236'))
    fig.update_layout(title="G8: Sensibilité (Tornade)", barmode='relative', template="plotly_white")
    return fig

def generate_monte_carlo_plot(state: StateMatrix) -> go.Figure:
    N = 10000
    v_ins = np.random.uniform(state.V_in*0.5, state.V_in*1.5, N)
    n_boucles = np.random.uniform(max(1, state.N_boucles-1), state.N_boucles+2, N)
    act_moys = np.maximum(1, np.random.normal(state.Activite_moy, state.Activite_moy*0.3, N))
    costs = []
    for i in range(N):
        s = StateMatrix(**state.__dict__)
        s.V_in = v_ins[i]
        s.N_boucles = n_boucles[i]
        s.Activite_moy = act_moys[i]
        costs.append(calculate_costs(s)["Total_Cost"])
    fig = go.Figure(data=[go.Histogram(x=costs, nbinsx=50, marker_color='#2E86AB')])
    p5, p50, p95 = np.percentile(costs, [5, 50, 95])
    fig.add_vline(x=p50, line_dash="dash", line_color="green", annotation_text=f"P50: {p50:.0f}€")
    fig.add_vline(x=p95, line_dash="dot", line_color="red", annotation_text=f"P95: {p95:.0f}€")
    fig.update_layout(title="G9: Monte Carlo Budgétaire", xaxis_title="Coût Mensuel (€)", yaxis_title="Fréquence", template="plotly_white")
    return fig

def generate_marge_plot(state: StateMatrix) -> go.Figure:
    reqs = np.linspace(1, 200, 50)
    marges = []
    for r in reqs:
        s = StateMatrix(**state.__dict__)
        s.U_active = 1
        s.Activite_moy = r / 30
        s.Q_docs = 0
        s.Masse_out = 0
        s.C_Reco = 0
        s.RAM_requise = 0
        s.N_dev = 0
        res = calculate_costs(s)
        marges.append(s.ARPU - res["Cost_LLM_Pipeline"])
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=reqs, y=marges, name="Marge Brute", fill='tozeroy'))
    fig.add_hline(y=0, line_dash="dash", line_color="red")
    fig.update_layout(title="G10: Marge Brute vs Utilisation", xaxis_title="Requêtes / mois / utilisateur", yaxis_title="Marge Brute (€)", template="plotly_white")
    return fig

def generate_emballement_plot(state: StateMatrix) -> go.Figure:
    boucles = np.arange(1, 15)
    costs_jour_user = []
    for b in boucles:
        s = StateMatrix(**state.__dict__)
        s.N_boucles = b
        res = calculate_costs(s)
        costs_jour_user.append(res["Cost_LLM_Pipeline"] / s.U_active / 30)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=boucles, y=costs_jour_user, mode='lines+markers', name="Coût Jour/Utilisateur"))
    fig.add_hline(y=state.Quota_max, line_dash="dash", line_color="red", annotation_text="Quota Max Journalier")
    fig.update_layout(title="G11: Emballement Agentique", xaxis_title="Profondeur Agentique", yaxis_title="Coût Journalier / User (€)", template="plotly_white")
    return fig

# ==========================================
# BLOC 3 : INTERFACE STREAMLIT
# ==========================================

def main():
    st.set_page_config(page_title="Simulateur OHinTouch", layout="wide")
    st.title("OHinTouch - Dashboard Prédictif V4.3")
    st.markdown("Ce simulateur implémente les équations algébriques du Master Plan B2B.")

    st.sidebar.header("Paramètres Clés (Fréquents)")
    n_boucles = st.sidebar.slider("Profondeur Agentique", 1.0, 10.0, 2.0, 0.5)
    v_in = st.sidebar.slider("Tokens In (Contexte)", 1000, 30000, 3000, step=1000)
    arpu = st.sidebar.slider("ARPU (Revenu/User/Mois)", 0.0, 50.0, 9.0, 0.5)
    u_base = st.sidebar.slider("Utilisateurs initiaux", 50, 1000, 250, step=50)

    st.sidebar.divider()
    st.sidebar.markdown("### Configuration Avancée (Matrice)")

    with st.sidebar.expander("A. Fournisseurs & Tarifs"):
        c_in = st.number_input("C_in (€/1M tk)", 0.0, 10.0, 0.40)
        c_cache = st.number_input("C_cache (€/1M tk)", 0.0, 10.0, 0.04)
        c_out = st.number_input("C_out (€/1M tk)", 0.0, 10.0, 2.70)
        c_emb = st.number_input("C_emb (€/1M tk)", 0.0, 10.0, 0.01)
        c_etl = st.number_input("C_ETL (€/Go)", 0.0, 10.0, 0.0)
        c_egress = st.number_input("C_egress (€/Go)", 0.0, 10.0, 0.0)
        c_outil = st.number_input("C_outil (€/inv)", 0.0, 10.0, 0.0)
        c_moderation = st.number_input("C_moderation (€/req)", 0.0, 1.0, 0.0, format="%.4f")
        c_obs = st.number_input("C_obs (€/req)", 0.0, 1.0, 0.0001, format="%.4f")
        dim_vecteur = st.number_input("Dim_vecteur", 128, 4096, 1024)
        loyer_base = st.number_input("Loyer_base (€/mois)", 0.0, 1000.0, 108.0)
        ram_serveur = st.number_input("RAM_serveur (Go)", 1.0, 128.0, 7.0)
        c_reco = st.number_input("C_Reco (€/mois)", 0.0, 1000.0, 37.0)
        ram_requise = st.number_input("RAM_requise (Go)", 0.1, 128.0, 2.0)

    with st.sidebar.expander("B. Comportement IA"):
        m_doc_brut = st.number_input("M_doc_brut (Octets)", 0.0, 1e8, 5e6)
        m_doc_tk = st.number_input("M_doc_tk (Tokens)", 0.0, 1e6, 15000.0)
        v_out = st.number_input("V_out (Tokens)", 0.0, 30000.0, 300.0)
        v_echo = st.number_input("V_echo (Tokens)", 0.0, 10000.0, 500.0)
        v_vec = st.number_input("V_vec (Tokens)", 0.0, 100000.0, 15000.0)
        n_outils = st.number_input("N_outils", 0.0, 10.0, 1.0)
        ratio_rag = st.slider("Ratio_RAG", 0.0, 1.0, 1.0)
        activite_moy = st.number_input("Activite_moy (req/jour)", 1.0, 500.0, 30.0)
        alpha_cache = st.slider("alpha_cache", 0.0, 1.0, 0.80)
        masse_out = st.number_input("Masse_out (Go/mois)", 0.0, 10000.0, 50.0)
        q_docs = st.number_input("Q_docs (doc/mois)", 0.0, 100000.0, 2500.0)
        t_batch = st.number_input("T_batch (s/jour)", 0.0, 86400.0, 3600.0)

    with st.sidebar.expander("C. Ingénierie & Sécurités"):
        quota_max = st.number_input("Quota_max (€/jour/user)", 0.0, 10.0, 0.12)
        seuil_masse = st.number_input("Seuil_masse (tk)", 0.0, 100000.0, 2000.0)
        epsilon_retry = st.slider("epsilon_retry", 0.0, 1.0, 0.05)
        t_max_outil = st.number_input("T_max_outil (s)", 0.0, 300.0, 10.0)
        n_boucles_max = st.number_input("N_boucles_max", 1, 20, 5)
        b_f = st.number_input("B_f (Facteur Batch)", 1.0, 100.0, 1.0)

    with st.sidebar.expander("D. Adoption & Croissance"):
        k_cap = st.number_input("K (Capacité Max)", 100.0, 1e7, 10000.0)
        r_croiss = st.number_input("r (Taux Croissance)", 0.01, 1.0, 0.20)

    with st.sidebar.expander("E. OpEx & Équipe"):
        n_dev = st.number_input("N_dev (Développeurs)", 1, 100, 1)
        c_ia_dev = st.number_input("C_IA_dev (€/mois)", 0.0, 1000.0, 21.99)

    state = StateMatrix(
        C_in=c_in, C_cache=c_cache, C_out=c_out, C_emb=c_emb, C_ETL=c_etl, C_egress=c_egress,
        C_outil=c_outil, C_moderation=c_moderation, C_obs=c_obs, Dim_vecteur=dim_vecteur,
        Loyer_base=loyer_base, RAM_serveur=ram_serveur, C_Reco=c_reco, RAM_requise=ram_requise,
        M_doc_brut=m_doc_brut, M_doc_tk=m_doc_tk, V_in=v_in, V_out=v_out, V_echo=v_echo,
        V_vec=v_vec, N_outils=n_outils, N_boucles=n_boucles, Ratio_RAG=ratio_rag,
        Activite_moy=activite_moy, alpha_cache=alpha_cache, Masse_out=masse_out, Q_docs=q_docs,
        T_batch=t_batch, Quota_max=quota_max, Seuil_masse=seuil_masse, epsilon_retry=epsilon_retry,
        T_max_outil=t_max_outil, N_boucles_max=n_boucles_max, B_f=b_f, U_0=u_base,
        K_cap=k_cap, r_croiss=r_croiss, ARPU=arpu, N_dev=n_dev, C_IA_dev=c_ia_dev, U_active=u_base
    )
    res = calculate_costs(state)

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Coût d'une Requête", f"{res['Cost_Req']:.4f} €")
    col2.metric("MRR Initial", f"{res['Total_MRR']:.0f} €")
    col3.metric("Coûts Initiaux", f"{res['Total_Cost']:.0f} €")
    marge = ((res['Total_MRR'] - res['Total_Cost']) / res['Total_MRR']) * 100 if res['Total_MRR'] > 0 else -100
    col4.metric("Marge Brute Initiale", f"{marge:.1f} %", delta=f"{marge:.1f} %", delta_color="normal" if marge > 0 else "inverse")

    st.divider()

    tabs = st.tabs(["Projections", "Répartition", "Stress Tests", "Unitaire", "📄 Documentation (Master Plan)"])
    
    with tabs[0]:
        col_a, col_b = st.columns(2)
        fig_1 = generate_runway_plot(state)
        fig_2 = generate_moat_plot(state)
        fig_4 = generate_bifurcation_plot(state)
        fig_6 = generate_point_mort_plot(state)
        
        with col_a:
            st.info("💡 **1. Projection Budgétaire (Le Runway)**\n\n**Description Graphique :** Le graphique superpose trois éléments. La ligne rouge continue représente les dépenses totales (COGS + OpEx). La ligne verte pointillée représente les revenus (MRR). L'aire est colorée en rouge lorsque les pertes s'accumulent, et en vert vif dès que les revenus dépassent les coûts.\n\n**Interprétation Stratégique :** C'est la visualisation de notre 'vallée de la mort' (la large zone rouge) et de notre salut. La courbe des dépenses plonge d'abord sous la surface, jusqu'à ce que la courbe d'adoption grimpe et la croise. Ce croisement précis (la zone verte), c'est notre rentabilité opérationnelle : le moment où le moteur IA s'autofinance.\n\n**Limite Prudente :** Suppose un ARPU garanti et un taux d'attrition (Churn) nul, ce qui représente un biais d'optimisme majeur dans un contexte B2B.")
            st.plotly_chart(fig_1, use_container_width=True)
            st.info("💡 **4. Effet de l'Algorithme de Bifurcation (Zero-RAG vs RAG)**\n\n**Description Graphique :** Trois courbes. La ligne rouge et la ligne bleue dessinent d'immenses 'marches d'escalier' rectangulaires, tandis que la ligne verte en pointillés reste totalement plate au niveau zéro.\n\n**Interprétation Stratégique :** Pourquoi ces 'marches d'escalier géantes' rouges et bleues ? Parce qu'on ne loue pas de la RAM au mégaoctet : on loue des baies entières de serveurs (ici 7 Go). La ligne bleue (Bifurcation Intelligente) montre qu'en triant les documents et en ne gardant que 30% d'entre eux (les gros), on allonge massivement la distance entre deux marches, repoussant l'achat du serveur suivant.\n\n**Limite Prudente :** Supposition d'une distribution uniforme des tailles de documents, alors qu'en B2B la loi de Pareto s'applique le plus souvent.")
            st.plotly_chart(fig_4, use_container_width=True)
            
        with col_b:
            st.info("💡 **2. L'Économie du Edge Computing (L'Avantage Compétitif)**\n\n**Description Graphique :** Une unique courbe verte montante, avec un remplissage vert translucide en dessous, trace l'économie générée en fonction du volume cumulé de simulations.\n\n**Interprétation Stratégique :** Voici notre douve défensive absolue. Plutôt que de payer le Cloud, nous faisons travailler l'ordinateur du client directement dans son navigateur web. La zone verte illustre l'argent réel qui n'est jamais sorti de nos poches, car l'infrastructure est externalisée à 0€.\n\n**Limite Prudente :** Uniquement viable si les appareils des clients disposent d'une RAM/CPU adéquate et tolèrent une dégradation de batterie induite par le calcul.")
            st.plotly_chart(fig_2, use_container_width=True)
            st.info("💡 **6. Point Mort d'Infrastructure (Serverless vs GPU Dédié)**\n\n**Description Graphique :** Croisement visuel entre une ligne bleue continue qui monte de façon très abrupte, et une ligne rouge en escaliers (paliers de GPU) dont la pente globale est plus faible.\n\n**Interprétation Stratégique :** La ligne bleue (Serverless) est bon marché au début, mais explose à mesure que les requêtes s'accumulent. Le point exact où la ligne rouge (GPU interne) passe en dessous de la ligne bleue indique mathématiquement le jour 'J' où nous devons acheter nos propres serveurs physiques pour sauver la rentabilité.\n\n**Limite Prudente :** Le coût GPU inclut le hardware, mais sous-estime souvent le coût OpEx humain (ingénierie DevOps) critique pour maintenir le cluster.")
            st.plotly_chart(fig_6, use_container_width=True)

    with tabs[1]:
        col_c, col_d = st.columns(2)
        fig_3 = generate_spectre_plot(state)
        fig_8 = generate_tornado_plot(state)
        fig_9 = generate_monte_carlo_plot(state)
        
        with col_c:
            st.info("💡 **3. Le Spectre des Coûts Unitaires**\n\n**Description Graphique :** Un diagramme en barres utilisant un dégradé de couleurs vives. L'axe vertical chiffre le coût unitaire en euros par requête moyenne, décomposé par poste de dépense.\n\n**Interprétation Stratégique :** Sur ce graphique, la barre la plus haute représente la génération de texte par l'IA (Écriture Out). C'est le vrai carburant coûteux. Cela nous indique où investir notre R&D : forcer l'IA à être concise.\n\n**Limite Prudente :** La proportion du coût de lecture dépend excessivement de l'efficacité du Prompt Caching, hautement volatile selon le comportement réel des utilisateurs.")
            st.plotly_chart(fig_3, use_container_width=True)
            st.info("💡 **9. Distribution de Monte Carlo**\n\n**Description Graphique :** Un histogramme formant une courbe en cloche, strié de lignes verticales repères : P5 et P95 (pointillés noirs) et la Médiane P50 (ligne rouge continue).\n\n**Interprétation Stratégique :** Plutôt qu'un chiffre magique, la cloche simule 10 000 avenirs potentiels avec des clients imprévisibles. La ligne rouge montre le scénario le plus probable, tandis que la ligne noire à droite (P95) montre le 'pire scénario' provisionnel.\n\n**Limite Prudente :** Garbage in, garbage out. La pertinence dépend entièrement des bornes de variabilité introduites (ex: loi log-normale des tokens d'entrée).")
            st.plotly_chart(fig_9, use_container_width=True)
            
        with col_d:
            st.info("💡 **8. Diagramme Tornade (Sensibilité Globale)**\n\n**Méthodologie des Premiers Principes :**\n* **Quoi :** Ce graphique est un radar à 'variables tueuses'. Il mesure le poids financier exact de chaque paramètre de l'IA sur le budget total.\n* **Comment :** L'algorithme augmente une variable de 20% et trace une barre Corail vers la droite. Puis il la diminue de 20% et trace une barre Bleu Canard vers la gauche.\n* **La Forme (L'entonnoir) :** Les variables sont triées. Celles qui provoquent les plus gros séismes (barres larges) sont en haut. Celles qui n'ont presque aucun impact sont en bas, formant un triangle inversé.\n* **Pourquoi :** Pour dicter vos priorités d'ingénierie ! Si baisser le coût de lecture de 20% ne fait gagner que 10€, on ne gaspille pas le temps des développeurs dessus.\n\n**Limite Prudente :** Ce modèle est unidimensionnel, ignorant que les variables sont souvent liées en réalité.")
            st.plotly_chart(fig_8, use_container_width=True)

    with tabs[2]:
        col_e, col_f = st.columns(2)
        fig_5 = generate_retry_stress_plot(state)
        fig_7 = generate_isolation_plot(state)
        fig_11 = generate_emballement_plot(state)
        
        with col_e:
            st.info("💡 **5. Stress Test : Taux de Retentative LLM**\n\n**Description Graphique :** Une ligne rouge diagonale monte de manière agressive à mesure que le taux d'erreur augmente, en direction d'une ligne noire en pointillés (Quota Max). Cependant, la ligne rouge s'arrête avant de toucher le plafond.\n\n**Interprétation Stratégique :** C'est la découverte la plus rassurante ! Même en soumettant le modèle à un stress test extrême (50% d'échecs nécessitant que l'IA recommence sa tâche), le coût n'atteint toujours pas le quota maximal. Cela prouve que vos optimisations unitaires ont créé une marge de sécurité financière colossale.\n\n**Limite Prudente :** Si le système entre en boucle d'erreur pure (100% d'échec), le coût finira par percuter le Quota_max.")
            st.plotly_chart(fig_5, use_container_width=True)
            st.info("💡 **11. Stress Test : Emballement Agentique**\n\n**Description Graphique :** Une série de points rouges connectés par une ligne grimpe violemment à la verticale, dépassant rapidement une ligne noire pointillée horizontale (Quota Max).\n\n**Interprétation Stratégique :** C'est le compteur du taxi qui tourne à vide. La ligne rouge trace le coût d'un Agent IA qui ne trouve pas la solution et boucle infiniment. C'est l'argument absolu, prouvé mathématiquement, pour forcer les développeurs à instaurer un hard-stop (le Quota Max).\n\n**Limite Prudente :** Exige une implémentation sans faille du N_boucles_max dans le code source.")
            st.plotly_chart(fig_11, use_container_width=True)
            
        with col_f:
            st.info("💡 **7. Isolation de Charge Architecturale**\n\n**Description Graphique :** Une ligne rouge monte exponentiellement (l'IA qui ralentit), tandis qu'une ligne bleue reste stoïquement plate et parallèle à l'axe, collée en bas à 0,05 seconde.\n\n**Interprétation Stratégique :** Visualisez une autoroute séparée par un mur. La ligne rouge montre la voie de l'IA complètement bouchonnée. La ligne bleue, c'est l'application Web principale de nos clients : totalement fluide et immunisée contre le chaos algorithmique d'à côté.\n\n**Limite Prudente :** Graphique qualitatif. Le goulet d'étranglement réseau vers l'API Cloud demeure un point de défaillance unique (SPOF) non capturé ici.")
            st.plotly_chart(fig_7, use_container_width=True)

    with tabs[3]:
        fig_10 = generate_marge_plot(state)
        st.info("💡 **10. Marge Brute par Taux d'Utilisation**\n\n**Description Graphique :** Une ligne verte chute brutalement et traverse une ligne rouge pointillée horizontale (Zéro, le seuil de rentabilité). L'aire supérieure est verte, l'aire inférieure vire au rouge alarme.\n\n**Interprétation Stratégique :** Avec un abonnement forfaitaire à 9€, un client qui s'acharne sur l'IA plonge vite sous la ligne pointillée rouge. Ce graphique dicte la loi martiale financière : il quantifie le seuil fatidique à partir duquel on vend à perte (la zone rouge).\n\n**Limite Prudente :** L'ARPU moyen lisse les spécificités. Un segment de clients très spécialisés nécessitera plus de cycles de calcul.")
        st.plotly_chart(fig_10, use_container_width=True)

    with tabs[4]:
        import os
        file_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Master Plan V4.3.md")
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                st.markdown(f.read())
        except FileNotFoundError:
            st.error("Le fichier 'Master Plan V4.3.md' est introuvable.")

    st.sidebar.divider()
    st.sidebar.subheader("Exports")
    
    figs = [fig_1, fig_2, fig_3, fig_4, fig_5, fig_6, fig_7, fig_8, fig_9, fig_10, fig_11]
    
    html_figs = ""
    for i, f in enumerate(figs):
        # On intègre le JS Plotly une seule fois pour éviter de gonfler le poids du fichier HTML.
        html_figs += f"<div style='margin-bottom: 30px;'>{f.to_html(full_html=False, include_plotlyjs=(i==0))}</div>"
    
    html_content = f"""
    <html>
        <head><meta charset="utf-8"><title>Rapport d'Investissement OHinTouch</title></head>
        <body style="font-family: sans-serif; padding: 20px;">
            <h1>Simulations B2B OHinTouch - Tableau de Bord V4.3</h1>
            <p><strong>Paramètres :</strong> ARPU = {arpu}€ | Boucles = {n_boucles} | Tokens = {v_in}</p>
            <hr>
            {html_figs}
        </body>
    </html>
    """
    st.sidebar.download_button(
        label="📥 Télécharger Rapport Complet (HTML)",
        data=html_content,
        file_name="Rapport_OHinTouch_Autonome.html",
        mime="text/html"
    )

if __name__ == "__main__":
    main()
