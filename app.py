from datetime import datetime
import streamlit as st
import aws_backend as db
import weather_advisor as wa
import ui_theme as ui

st.set_page_config(page_title="ColdCircle | Pahunch Gaye?", layout="wide")
ui.apply_pro_theme()

@st.cache_data(ttl=600, show_spinner=False)
def get_cached_weather(city: str, age_group: str, demo_cold: bool):
    return wa.fetch_cold_wave_advisory(city, age_group, demo_cold)

with st.sidebar:
    st.subheader("Optional Live Email Delivery")
    st.caption("Leave blank to use AWS SNS / DynamoDB logging only, or enter Gmail SMTP details to send real emails during your demo.")
    smtp_sender = st.text_input("Sender Gmail Address", placeholder="yourname@gmail.com")
    smtp_pass = st.text_input("Gmail App Password", type="password", placeholder="16-character app password")
    smtp_cfg = {"sender": smtp_sender, "password": smtp_pass} if (smtp_sender and smtp_pass) else None

_, aws_status, _ = db.init_aws_resources()
all_records = db.list_checkins()
active_cnt = sum(1 for r in all_records if r["status"] == "ACTIVE")
esc_cnt = sum(1 for r in all_records if "ESCALATED" in r["status"] or r["status"] == "SOS_NEED_HELP")
safe_cnt = sum(1 for r in all_records if r["status"] in ("SAFE", "CLAIMED_C1"))

st.markdown(
    f'<div class="hero-box"><div class="hero-kicker">AWS Winter Safety &amp; Escalation Platform</div>'
    f'<div class="hero-title">ColdCircle &mdash; Pahunch Gaye?</div>'
    f'<div class="hero-sub">One-Tap Family Cold-Wave Check-In &amp; Timed Journey Escalation Guardian &bull; <strong>{aws_status}</strong></div></div>',
    unsafe_allow_html=True,
)

k1, k2, k3, k4 = st.columns(4)
k1.markdown(f'<div class="kpi-card"><div class="kpi-val">{len(all_records)}</div><div class="kpi-lbl">Total Sessions</div></div>', unsafe_allow_html=True)
k2.markdown(f'<div class="kpi-card"><div class="kpi-val" style="color:#D97706;">{active_cnt}</div><div class="kpi-lbl">Active Timers</div></div>', unsafe_allow_html=True)
k3.markdown(f'<div class="kpi-card"><div class="kpi-val" style="color:#DC2626;">{esc_cnt}</div><div class="kpi-lbl">Alerts / Escalations</div></div>', unsafe_allow_html=True)
k4.markdown(f'<div class="kpi-card"><div class="kpi-val" style="color:#059669;">{safe_cnt}</div><div class="kpi-lbl">Confirmed Safe</div></div>', unsafe_allow_html=True)
st.write("")

NAV_OPTIONS = [
    "01 | Live Check-In & Escalation Board",
    "02 | Start Journey Check-In",
    "03 | Start Family Cold-Wave Check",
    "04 | Tap-to-Ask Helper & Guide",
    "05 | AWS Architecture & Resource Plan",
]
active_view = st.radio("Select Workspace View", NAV_OPTIONS, horizontal=True, label_visibility="collapsed")

if active_view == NAV_OPTIONS[0]:
    c1, c2 = st.columns([2, 1])
    grace = c1.number_input("Contact 1 Claim Grace Window before Contact 2 Escalation (Seconds)", 5, 300, 15)
    if c2.button("Sync Timers & Evaluate Escalations", use_container_width=True):
        st.rerun()

    records = db.list_checkins()
    if not records:
        st.info("No active check-in sessions yet. Select '02 | Start Journey Check-In' or '03 | Start Family Cold-Wave Check' above.")
    for r in records:
        r = db.update_checkin_action(r["checkin_id"], "EVALUATE", int(grace), smtp_cfg=smtp_cfg)
        with st.container(border=True):
            st.markdown(f'<span class="badge-{r["status"]}">{r["status"]}</span> &nbsp; <strong>{r["person_name"]}</strong> ({r["checkin_type"]} &bull; {r["age_group"]}) &bull; ID: <code>{r["checkin_id"]}</code>', unsafe_allow_html=True)
            st.write(f"**Location:** {r['location_note']} *(Recorded: {r['location_recorded_at']})* &nbsp;|&nbsp; **Due:** {datetime.fromisoformat(r['due_at']).strftime('%I:%M:%S %p')}")
            ui.render_live_countdown(r["due_at"], r["status"], r["checkin_id"])
            note = st.text_input("Optional Custom Note / Question (Leave blank for one-tap reply)", key=f"note_{r['checkin_id']}", placeholder="e.g., Bus delayed by traffic, warming up indoors, or ask a question...")
            if st.button(f"I'M OKAY — Confirm {r['person_name']} Is Safe (No Login Required)", key=f"ok_{r['checkin_id']}", type="primary", use_container_width=True):
                db.update_checkin_action(r["checkin_id"], "IM_OKAY", custom_note=note, smtp_cfg=smtp_cfg); st.rerun()
            b1, b2, b3, b4, b5 = st.columns(5)
            if b1.button("Reached", key=f"r_{r['checkin_id']}", use_container_width=True):
                db.update_checkin_action(r["checkin_id"], "REACHED", custom_note=note, smtp_cfg=smtp_cfg); st.rerun()
            if b2.button("Running Late (+15m)", key=f"l_{r['checkin_id']}", use_container_width=True):
                db.update_checkin_action(r["checkin_id"], "SNOOZE_15", custom_note=note, smtp_cfg=smtp_cfg); st.rerun()
            if b3.button("Need Help (SOS)", key=f"h_{r['checkin_id']}", use_container_width=True):
                db.update_checkin_action(r["checkin_id"], "NEED_HELP", custom_note=note, smtp_cfg=smtp_cfg); st.rerun()
            if b4.button("Send Note", key=f"n_{r['checkin_id']}", use_container_width=True) and note.strip():
                db.update_checkin_action(r["checkin_id"], "CUSTOM_NOTE", custom_note=note, smtp_cfg=smtp_cfg); st.rerun()
            if b5.button("Contact 1: I'm On It", key=f"c_{r['checkin_id']}", use_container_width=True):
                db.update_checkin_action(r["checkin_id"], "CLAIM_C1", custom_note=note, smtp_cfg=smtp_cfg); st.rerun()
            with st.expander("AWS Step-Functions / DynamoDB Audit Log & Share Card"):
                st.code(f"ColdCircle Status [{r['status']}]\nPerson: {r['person_name']} ({r['age_group']})\nLocation: {r['location_note']} ({r['location_recorded_at']})\nContacts: {r['contact1_email']} -> {r['contact2_email']}", language="text")
                for log in r.get("audit_log", []):
                    st.text(log)

elif active_view == NAV_OPTIONS[1]:
    st.subheader("Have You Reached Home? (Timed Journey Check-In)")
    with st.form("j_form"):
        t_name = st.text_input("Traveller Name", placeholder="e.g., Aarav Sharma")
        t_loc = st.text_input("Chosen Location Note", placeholder="e.g., Central Station -> Home")
        t_mins = st.slider("Arrival Countdown (Minutes — set 1 to watch live ticking timer, or 0 for instant escalation)", 0, 120, 1)
        t_c1 = st.text_input("Contact 1 Email (Primary Responder)", placeholder="contact1@example.com")
        t_c2 = st.text_input("Contact 2 Email (Backup Escalation)", placeholder="contact2@example.com")
        if st.form_submit_button("Start Journey Check-In", type="primary", use_container_width=True):
            if t_name and t_loc and t_c1 and t_c2:
                rec = db.create_checkin("JOURNEY", t_name, t_loc, t_mins, t_c1, t_c2)
                st.success(f"Journey session {rec['checkin_id']} created! Select '01 | Live Check-In & Escalation Board' above to view.")
            else:
                st.error("Please fill in all fields.")

elif active_view == NAV_OPTIONS[2]:
    st.subheader("Are You Warm & Okay? (Age-Group Cold-Wave Check-In)")
    col_a, col_b = st.columns(2)
    city = col_a.text_input("City or Town", value="Chennai", placeholder="Enter any city or town")
    age_grp = col_b.selectbox("Protected Age Group", ["Seniors (60+)", "Children (Under 12)", "Adult (13-59)"])
    demo_cold = st.toggle("Simulate Heavy Cold-Wave Drop (Demo Mode)", value=True)
    adv = get_cached_weather(city, age_grp, demo_cold)
    ui.render_voice_brief(adv["advisory"], adv["severity"], "cold_tab")
    with st.form("p_form"):
        m_name = st.text_input("Parent or Child Name", placeholder="e.g., Lakshmi Devi / Kabir")
        m_loc = st.text_input("Chosen Home Location Note", value=adv["place"])
        m_mins = st.slider("Response Window (Minutes — set 1 to watch live ticking timer)", 0, 120, 1)
        m_c1 = st.text_input("Contact 1 Email", placeholder="family1@example.com")
        m_c2 = st.text_input("Contact 2 Email", placeholder="family2@example.com")
        if st.form_submit_button("Start Family Cold-Wave Check-In", type="primary", use_container_width=True):
            if m_name and m_c1 and m_c2:
                rec = db.create_checkin("FAMILY_COLD", m_name, m_loc, m_mins, m_c1, m_c2, age_grp, adv["advisory"])
                st.success(f"Cold-Wave check-in {rec['checkin_id']} created for {m_name}! Select '01 | Live Check-In & Escalation Board' above.")
            else:
                st.error("Please enter member name and both contact emails.")

elif active_view == NAV_OPTIONS[3]:
    st.subheader("Tap-to-Ask Deterministic Helper (Rule-Based, Zero AI Cost)")
    st.markdown('<div class="sos-banner">EMERGENCY NOTICE: ColdCircle is a check-in coordination tool, not a medical service. For urgent medical or life-threatening emergencies, Call 112 immediately.</div>', unsafe_allow_html=True)
    st.write("")
    for q, ans in ui.FAQ_ANSWERS.items():
        if st.button(q, key=f"faq_{q}", use_container_width=True):
            st.markdown(f'<div class="info-panel"><div class="hero-kicker">Verified Rule Answer</div><div style="color:#1E293B;">{ans}</div></div>', unsafe_allow_html=True)
    st.divider()
    st.subheader("Optional App Guide Explainer (Amazon Bedrock with Safe Fallback)")
    user_q = st.text_input("Ask how ColdCircle works (No medical advice)", placeholder="e.g., How does Contact 2 escalation work?")
    if st.button("Explain Feature") and user_q.strip():
        st.markdown(f'<div class="info-panel"><div class="hero-kicker">App Guide</div><div style="color:#1E293B;">{ui.ask_bedrock_app_explainer(user_q)}</div></div>', unsafe_allow_html=True)
        st.caption("Reminder: For urgent emergencies, Call 112. Alerts are controlled strictly by timers and fixed rules.")

elif active_view == NAV_OPTIONS[4]:
    st.subheader("Serverless AWS Architecture & Zero-Cost Student Deployment Plan")
    st.info("End-to-End Event Flow: Streamlit UI -> Amazon DynamoDB (ColdCircleCheckIns) -> AWS Step Functions (ColdCircleEscalationWorkflow) -> Amazon SNS (ColdCircleEscalationAlerts) -> Contact 1 ('I am On It') -> Contact 2 Fallback")
    st.markdown("- **Builder Center vs. AWS Cloud Account:** An AWS Builder Center profile provides learning badges and temporary workshop access, and is separate from a billed AWS Cloud account. Existing Builder Center accounts do not automatically qualify for new AWS Cloud account promotional credits.")
    st.markdown("- **Temporary 8-Hour Workshop Sandboxes:** Builder Center's free 8-hour workshop sandboxes are ideal for practicing AWS services during development, but because sandboxes reset after 8 hours, they cannot host a multi-day hackathon project.")
    st.markdown("- **Portable Zero-Cost Execution:** ColdCircle includes an AWS SAM template (`template.yaml`), runs seamlessly against LocalStack (`http://localhost:4566`) for local DynamoDB/SNS emulation, and includes an automatic local DynamoDB-compatible session store so the app never fails offline or without billing credentials.")
