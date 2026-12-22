import os
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core.data import Database, RadarSimulator
from core.logic import Kalkan, classify, classify_priority

st.set_page_config(page_title="KALKAN | Simulation", page_icon="🛰️", layout="wide")
st.markdown("""
<style>
.main {background:#081521;color:#e5edf5}
.block-container {padding-top:1.5rem}
.kalkan-title {font-size:2.2rem;font-weight:850;letter-spacing:.14em;color:#7dd3fc}
.kalkan-sub {color:#9fb3c8}
[data-testid="stMetric"] {background:#102638;padding:12px;border:1px solid #21435a;border-radius:12px}
</style>
""", unsafe_allow_html=True)

db_path = os.environ.get("KALKAN_DB_PATH", "kalkan_web.db")
if "db" not in st.session_state:
    st.session_state.db = Database(db_path)
if "radar" not in st.session_state:
    st.session_state.radar = RadarSimulator()
    st.session_state.guard = Kalkan(st.session_state.radar, st.session_state.db, "web-operator")
    st.session_state.radar.spawn("drone")
    st.session_state.radar.spawn("bird")
    st.session_state.radar.spawn("drone")
    st.session_state.guard.tick(0.1)

db, radar, guard = st.session_state.db, st.session_state.radar, st.session_state.guard
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False

if not st.session_state.authenticated:
    st.markdown('<div class="kalkan-title">KALKAN</div><div class="kalkan-sub">Synthetic RF Monitoring & Counter-UAS Demonstrator</div>', unsafe_allow_html=True)
    st.info("Simulation only. All contacts and RF measurements are synthetic. No physical radar, RF receiver, or jamming hardware is connected.")
    with st.form("login"):
        username = st.text_input("Username", value="guard")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Sign in", use_container_width=True)
    if submitted:
        role = db.login(username, password)
        if role:
            st.session_state.authenticated = True
            st.session_state.role = role
            st.rerun()
        st.error("Invalid username or password.")
    st.caption("Demo credentials: admin / admin123 · guard / guard123. Change before any public or real deployment.")
    st.stop()

st.sidebar.markdown("## KALKAN")
st.sidebar.caption("Simulation control panel")
if st.sidebar.button("Advance simulation", use_container_width=True):
    if radar.running:
        if len(radar.contacts) < 5 and radar.rng.random() < 0.35:
            radar.spawn()
        guard.tick(1.0)
    st.rerun()
if st.sidebar.button("Pause / Resume", use_container_width=True):
    radar.stop() if radar.running else radar.start()
    st.rerun()
st.sidebar.write("Simulation:", "RUNNING" if radar.running else "PAUSED")
if st.sidebar.button("Add synthetic drone"):
    radar.spawn("drone"); guard.tick(0.01); st.rerun()
if st.sidebar.button("Add synthetic bird"):
    radar.spawn("bird"); guard.tick(0.01); st.rerun()
guard.safe_radius = st.sidebar.slider("Safe-zone radius (m)", 100, 900, int(guard.safe_radius), 50)
if st.session_state.role == "admin":
    guard.auto_jam = st.sidebar.toggle("Auto-response (simulation only)", value=guard.auto_jam)
st.sidebar.caption("Response actions are simulated state changes only; no RF transmission occurs.")

st.markdown('<div class="kalkan-title">KALKAN</div><div class="kalkan-sub">Synthetic RF Monitoring & Counter-UAS Demonstrator</div>', unsafe_allow_html=True)
st.warning("ACADEMIC DEMONSTRATION — synthetic data only. This application does not detect real aircraft or control physical countermeasure equipment.")
contacts = list(radar.contacts)
drones = [c for c in contacts if classify(c) == "drone"]
birds = [c for c in contacts if classify(c) == "bird"]
stats = db.stats()
cols = st.columns(5)
for col, label, value in zip(cols, ["Virtual objects", "Drone-like", "Bird-like", "Safe-zone alerts", "Simulated responses"],
                             [len(contacts), len(drones), len(birds), stats["Safe-zone alerts"], stats["Jams (simulated)"]]):
    col.metric(label, value)

left, right = st.columns([1.35, 1])
with left:
    st.subheader("Virtual radar view")
    fig = go.Figure()
    fig.add_shape(type="circle", x0=-guard.safe_radius, y0=-guard.safe_radius,
                  x1=guard.safe_radius, y1=guard.safe_radius,
                  line=dict(color="#fbbf24", dash="dash", width=2))
    for radius in [250, 500, 750, 1000]:
        fig.add_shape(type="circle", x0=-radius, y0=-radius, x1=radius, y1=radius,
                      line=dict(color="#29465b", width=1))
    fig.add_trace(go.Scatter(x=[0], y=[0], mode="markers",
                             marker=dict(size=12, color="#e2e8f0"), name="Protected site"))
    if contacts:
        fig.add_trace(go.Scatter(
            x=[c.x for c in contacts], y=[c.y for c in contacts], mode="markers+text",
            text=[f"#{c.id} {classify(c).upper()}" for c in contacts], textposition="top center",
            marker=dict(size=12, color=["#fb7185" if classify(c) == "drone" and not c.jammed else "#94a3b8" for c in contacts]),
            name="Synthetic contacts"))
    fig.update_layout(height=450, paper_bgcolor="#081521", plot_bgcolor="#081521",
                      font_color="#dce8f2", xaxis_title="East / West (m)",
                      yaxis_title="North / South (m)", yaxis=dict(scaleanchor="x"),
                      margin=dict(l=10, r=10, t=10, b=10), showlegend=False)
    st.plotly_chart(fig, use_container_width=True)
with right:
    st.subheader("Synthetic RF spectrum · 2400–2480 MHz")
    spectrum = guard.latest_spectrum
    sf = go.Figure(go.Scatter(
        x=[2400 + i * (80 / max(len(spectrum)-1, 1)) for i in range(len(spectrum))],
        y=spectrum, mode="lines", fill="tozeroy", line=dict(color="#38bdf8", width=2)))
    sf.update_layout(height=220, paper_bgcolor="#081521", plot_bgcolor="#0b1b2a",
                     font_color="#dce8f2", xaxis_title="Frequency (MHz)",
                     yaxis_title="Power (dBm)", margin=dict(l=10, r=10, t=10, b=35))
    st.plotly_chart(sf, use_container_width=True)
    st.subheader("Virtual object details")
    rows = [{"ID": f"#{c.id}", "Class": classify(c).upper(), "Range (m)": round(c.distance, 1),
             "Priority": classify_priority(classify(c), c.distance, guard.safe_radius),
             "RF link": "Yes" if c.rf_link else "No",
             "State": "Simulated response" if c.jammed else "Tracking"} for c in contacts]
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True, height=230)

st.subheader("Synthetic event and alert history")
notifications = db.get_notifications(limit=30)
if notifications:
    nd = pd.DataFrame(notifications, columns=["ID", "Time", "Event", "Priority", "Category", "Message", "Read"])
    st.dataframe(nd[["Time", "Event", "Priority", "Category", "Message", "Read"]],
                 use_container_width=True, hide_index=True)
else:
    st.caption("No notifications recorded yet.")

st.subheader("Simulation-only response controls")
if drones:
    selected = st.selectbox("Select a virtual drone-like contact", [c.id for c in drones],
                            format_func=lambda x: f"Virtual object #{x}")
    if st.button("Apply simulated response"):
        if guard.jam(selected):
            st.success("Simulated response recorded. No RF signal was transmitted.")
        else:
            st.info("Object is outside the safe zone or already has a simulated response.")
        st.rerun()
else:
    st.caption("No drone-like virtual contacts currently available.")

st.subheader("Reports")
st.dataframe(pd.DataFrame([{"Metric": k, "Value": v} for k, v in stats.items()]),
             use_container_width=True, hide_index=True)
headers, records = db.history("signals", -1)
csv_data = pd.DataFrame(records, columns=headers).to_csv(index=False).encode("utf-8")
st.download_button("Download synthetic signal history (CSV)", csv_data,
                   "kalkan_signal_history.csv", "text/csv")
st.caption("KALKAN · Academic software demonstrator · Synthetic data only · Not for operational use")
