from datetime import datetime
import streamlit as st
import aws_backend as db
import weather_advisor as wa

st.set_page_config(page_title="ColdCircle | Pahunch Gaye?", page_icon="❄️", layout="wide")

_, aws_status, sns_arn = db.init_aws_resources()
st.title("❄️ ColdCircle — Pahunch Gaye?")
st.caption(f"Winter Journey & Age-Aware Family Cold-Wave Check-In Guardian | AWS Status: **{aws_status}**")

tab1, tab2, tab3 = st.tabs(["🚗 Winter Journey Check-In", "🧣 Family Cold-Wave Check-In", "📋 Live Escalation Board & AWS Logs"])

with tab1:
    st.subheader("Have You Reached Home? (Timed Two-Contact Check-In)")
    with st.form("journey_form"):
        c1, c2 = st.columns(2)
        traveller = c1.text_input("Traveller Name", placeholder="e.g., Aarav Sharma")
        location = c2.text_input("Last Shared Location / Route", placeholder="e.g., NH-44 Toll Plaza -> Home")
        mins = st.slider("Expected Arrival Timer (Minutes — use 0 for instant escalation demo)", 0, 120, 15)
        e1, e2 = st.columns(2)
        contact1 = e1.text_input("Contact 1 Email (Primary Responder)", placeholder="contact1@example.com")
        contact2 = e2.text_input("Contact 2 Email (Backup Escalation)", placeholder="contact2@example.com")
        if st.form_submit_button("Start Journey Check-In", type="primary"):
            if traveller and location and contact1 and contact2:
                rec = db.create_checkin("JOURNEY", traveller, location, mins, contact1, contact2)
                st.success(f"Check-in **{rec['checkin_id']}** saved to DynamoDB! Due at {datetime.fromisoformat(rec['due_at']).strftime('%I:%M %p')}.")
            else:
                st.error("Please fill in all fields.")

with tab2:
    st.subheader("Are You Warm & Okay? (Age-Group Cold-Wave Advisory + Check-In)")
    col_a, col_b = st.columns(2)
    city = col_a.text_input("City or Town", value="New Delhi", placeholder="Enter any city (e.g., Chennai, Shimla, Bengaluru)")
    age_grp = col_b.selectbox("Family Member Age Group", ["Seniors (60+)", "Children (Under 12)", "Adult (13-59)"])
    demo_cold = st.checkbox("Simulate Heavy Cold-Wave Drop (Demo Mode for Judges)", value=True)
    adv = wa.fetch_cold_wave_advisory(city, age_grp, demo_cold)

    if adv["severity"] == "RED":
        st.error(f"🚨 {adv['advisory']}")
    elif adv["severity"] == "AMBER":
        st.warning(f"⚠️ {adv['advisory']}")
    else:
        st.success(f"✅ {adv['advisory']}")

    with st.form("parent_form"):
        p1, p2 = st.columns(2)
        member = p1.text_input("Family Member Name", placeholder="e.g., Lakshmi Devi / Little Kabir")
        home_loc = p2.text_input("Home Location Note", value=adv["place"])
        p_mins = st.slider("Check-In Response Window (Minutes — 0 for instant demo)", 0, 120, 15)
        pe1, pe2 = st.columns(2)
        p_c1 = pe1.text_input("Contact 1 Email", placeholder="family1@example.com")
        p_c2 = pe2.text_input("Contact 2 Email", placeholder="family2@example.com")
        if st.form_submit_button("Start Family Cold-Wave Check-In", type="primary"):
            if member and p_c1 and p_c2:
                rec = db.create_checkin("FAMILY_COLD", member, home_loc, p_mins, p_c1, p_c2, age_grp, adv["advisory"])
                st.success(f"Cold-Wave Check-in **{rec['checkin_id']}** created for {member} ({age_grp})!")
            else:
                st.error("Please enter member name and both contact emails.")

with tab3:
    st.subheader("Live Check-Ins, One-Tap Actions & Step-Functions Escalation")
    grace = st.number_input("Contact 1 Claim Grace Window before Contact 2 Escalation (Seconds)", 5, 300, 15)
    if st.button("🔄 Refresh Timers & Evaluate Escalations"):
        for item in db.list_checkins():
            db.update_checkin_action(item["checkin_id"], "EVALUATE", int(grace))

    records = db.list_checkins()
    if not records:
        st.info("No check-ins yet. Create one in Tab 1 or Tab 2!")
    for r in records:
        r = db.update_checkin_action(r["checkin_id"], "EVALUATE", int(grace))
        with st.container(border=True):
            st.markdown(f"**[{r['status']}] {r['person_name']}** ({r['checkin_type']} • {r['age_group']}) | ID: `{r['checkin_id']}`")
            st.write(f"📍 **Last Location:** {r['location_note']} *(Recorded: {r['location_recorded_at']})* | ⏰ **Due:** {datetime.fromisoformat(r['due_at']).strftime('%I:%M:%S %p')}")
            b1, b2, b3 = st.columns(3)
            if b1.button("✅ I'm Safe", key=f"safe_{r['checkin_id']}"):
                db.update_checkin_action(r["checkin_id"], "SAFE")
                st.rerun()
            if b2.button("⏳ +15 Mins", key=f"snooze_{r['checkin_id']}"):
                db.update_checkin_action(r["checkin_id"], "SNOOZE_15")
                st.rerun()
            if b3.button("🙋 Contact 1: I'm On It", key=f"claim_{r['checkin_id']}"):
                db.update_checkin_action(r["checkin_id"], "CLAIM_C1")
                st.rerun()
            with st.expander("View AWS SNS / DynamoDB Audit Log"):
                for log in r.get("audit_log", []):
                    st.text(log)
