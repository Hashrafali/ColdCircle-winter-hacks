import os
import boto3
import streamlit as st
import streamlit.components.v1 as components

FAQ_ANSWERS = {
    "What happens if I don't reply on time?": "When your timer expires without a reply, Contact 1 is immediately alerted with your last shared location and timestamp. If Contact 1 does not tap 'I'm On It' within the grace window, Contact 2 is automatically alerted.",
    "How is my location privacy protected?": "ColdCircle never tracks continuous background GPS. It records only the location note you explicitly share when starting a check-in, and automatically purges that location once you tap 'I'm Okay' or 'Reached'.",
    "What does 'Need Help' do?": "Tapping 'Need Help' bypasses the countdown timer and immediately triggers an urgent alert to both Contact 1 and Contact 2 simultaneously. For life-threatening emergencies, always Call 112.",
    "How does the Age-Group Cold Advisory work?": "Live temperature and wind speed are checked against fixed safety thresholds. When severe cold is detected, Seniors (60+) and Children (Under 12) receive clear stay-indoors warnings.",
}

def apply_pro_theme():
    st.markdown("""
    <style>
    .stApp { background: linear-gradient(180deg, #F5F3FF 0%, #F8FAFC 100%); }
    /* Segmented Pill Navigation Bar (Replaces plain text links) */
    div[data-testid="stRadio"] > div[role="radiogroup"] {
        display: flex; flex-wrap: wrap; gap: 10px; background: #FFFFFF;
        padding: 10px; border-radius: 14px; border: 1px solid #E2E8F0;
        box-shadow: 0 4px 14px rgba(109, 40, 217, 0.06); margin-bottom: 14px;
    }
    div[data-testid="stRadio"] > div[role="radiogroup"] > label {
        background: #F8FAFC; border: 1px solid #CBD5E1; border-radius: 10px;
        padding: 10px 18px; cursor: pointer; font-weight: 700; color: #334155;
        transition: all 0.18s ease; margin: 0 !important;
    }
    div[data-testid="stRadio"] > div[role="radiogroup"] > label:hover {
        border-color: #6D28D9; background: #F5F3FF; color: #6D28D9; transform: translateY(-1px);
    }
    div[data-testid="stRadio"] > div[role="radiogroup"] > label:has(input:checked) {
        background: #6D28D9 !important; border-color: #6D28D9 !important;
        color: #FFFFFF !important; box-shadow: 0 4px 12px rgba(109, 40, 217, 0.28);
    }
    div[data-testid="stRadio"] > div[role="radiogroup"] > label:has(input:checked) p {
        color: #FFFFFF !important;
    }
    div[data-testid="stRadio"] > div[role="radiogroup"] > label > div:first-child { display: none; }
    /* Cards & Badges */
    .hero-box { background: #FFFFFF; border: 1px solid #E2E8F0; border-left: 6px solid #6D28D9; border-radius: 14px; padding: 22px 26px; margin-bottom: 16px; box-shadow: 0 4px 16px rgba(109, 40, 217, 0.08); }
    .hero-kicker { font-size: 0.74rem; font-weight: 700; letter-spacing: 1.4px; color: #6D28D9; text-transform: uppercase; margin-bottom: 4px; }
    .hero-title { font-size: 1.95rem; font-weight: 800; color: #1E1B4B; margin: 0; letter-spacing: -0.5px; }
    .hero-sub { color: #475569; font-size: 0.94rem; margin-top: 6px; }
    .kpi-card { background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 12px; padding: 16px 18px; box-shadow: 0 2px 10px rgba(15, 23, 42, 0.04); }
    .kpi-val { font-size: 1.75rem; font-weight: 800; color: #1E1B4B; line-height: 1.2; }
    .kpi-lbl { font-size: 0.74rem; color: #64748B; text-transform: uppercase; font-weight: 700; letter-spacing: 0.7px; margin-top: 4px; }
    .info-panel { background: #FFFFFF; border: 1px solid #DDD6FE; border-left: 5px solid #6D28D9; border-radius: 10px; padding: 16px 20px; margin: 12px 0; color: #1E293B; }
    .sos-banner { background: #FEF2F2; border: 1px solid #FECACA; border-left: 5px solid #DC2626; color: #991B1B; border-radius: 10px; padding: 12px 16px; font-size: 0.9rem; font-weight: 700; margin-top: 8px; }
    .badge-SAFE, .badge-GREEN { background: #DCFCE7; color: #166534; border: 1px solid #86EFAC; padding: 3px 10px; border-radius: 6px; font-size: 0.74rem; font-weight: 700; }
    .badge-ACTIVE, .badge-AMBER { background: #FEF3C7; color: #92400E; border: 1px solid #FCD34D; padding: 3px 10px; border-radius: 6px; font-size: 0.74rem; font-weight: 700; }
    .badge-ESCALATED_C1, .badge-ESCALATED_C2, .badge-SOS_NEED_HELP, .badge-RED { background: #FEE2E2; color: #991B1B; border: 1px solid #FCA5A5; padding: 3px 10px; border-radius: 6px; font-size: 0.74rem; font-weight: 700; }
    .badge-CLAIMED_C1 { background: #EDE9FE; color: #5B21B6; border: 1px solid #C4B5FD; padding: 3px 10px; border-radius: 6px; font-size: 0.74rem; font-weight: 700; }
    </style>
    """, unsafe_allow_html=True)

def translate_brief(advisory: str, severity: str, lang: str) -> str:
    if lang == "Telugu (తెలుగు)":
        return "తీవ్రమైన చలి హెచ్చరిక: ఉదయం వేళ బయటకు వెళ్లకండి. వెచ్చని దుస్తులు ధరించండి మరియు యాప్‌లో సేఫ్ అని నిర్ధారించండి." if severity == "RED" else "శీతాకాలపు జాగ్రత్త: చలిగా ఉంది, వెచ్చని దుస్తులు వేసుకోండి మరియు సమయానికి చెక్-ఇన్ పూర్తి చేయండి."
    if lang == "Tamil (தமிழ்)":
        return "கடும் குளிர் எச்சரிக்கை: அதிகாலையில் வெளியே செல்ல வேண்டாம். கதகதப்பான உடை அணியவும்." if severity == "RED" else "குளிர்கால பாதுகாப்பு: குளிராக உள்ளது, நேரத்திற்குள் செக்-இன் செய்யவும்."
    if lang == "Hindi (हिंदी)":
        return "भारी शीतलहर चेतावनी: सुबह जल्दी बाहर न जाएं। गर्म कपड़े पहनें और ऐप में सुरक्षित होने की पुष्टि करें।" if severity == "RED" else "सर्दी सुरक्षा सलाह: मौसम ठंडा है, गर्म कपड़े पहनें और समय पर चेक-इन पूरा करें।"
    return advisory

def render_voice_brief(advisory: str, severity: str, key_prefix: str):
    lang = st.selectbox("Advisory Language & Audio Read-Aloud", ["English", "Telugu (తెలుగు)", "Tamil (தமிழ்)", "Hindi (हिंदी)"], key=f"lang_{key_prefix}")
    msg = translate_brief(advisory, severity, lang)
    st.markdown(f'<div class="info-panel"><div class="hero-kicker">Cold-Wave Safety Advisory &bull; {lang}</div><div style="color:#1E293B;font-size:0.95rem;font-weight:500;">{msg}</div></div>', unsafe_allow_html=True)
    safe_text = msg.replace('"', '').replace("'", "")
    components.html(f"""<button onclick="const u=new SpeechSynthesisUtterance('{safe_text}'); window.speechSynthesis.cancel(); window.speechSynthesis.speak(u);" style="background:#6D28D9;color:#FFFFFF;border:none;padding:9px 20px;border-radius:8px;font-size:12px;font-weight:700;cursor:pointer;font-family:sans-serif;letter-spacing:0.5px;">PLAY VOICE ADVISORY</button>""", height=46)

def render_live_countdown(due_iso: str, status: str, cid: str):
    if status != "ACTIVE":
        return
    components.html(f"""
    <div id="cd_{cid}" style="font-family:Inter,sans-serif;font-size:13px;font-weight:700;color:#6D28D9;background:#F5F3FF;border:1px solid #DDD6FE;padding:6px 12px;border-radius:6px;display:inline-block;margin-bottom:8px;">
      Calculating timer...
    </div>
    <script>
      const target_{cid} = new Date("{due_iso}").getTime();
      const el_{cid} = document.getElementById("cd_{cid}");
      const tick_{cid} = () => {{
        const diff = target_{cid} - Date.now();
        if (diff <= 0) {{
          el_{cid}.innerHTML = "TIMER EXPIRED - CLICK SYNC TO ESCALATE CONTACT 1";
          el_{cid}.style.color = "#DC2626"; el_{cid}.style.background = "#FEF2F2"; el_{cid}.style.borderColor = "#FECACA";
          return;
        }}
        const m = Math.floor(diff / 60000);
        const s = Math.floor((diff % 60000) / 1000);
        el_{cid}.innerHTML = "TIME REMAINING: " + String(m).padStart(2,'0') + ":" + String(s).padStart(2,'0');
      }};
      tick_{cid}();
      setInterval(tick_{cid}, 1000);
    </script>
    """, height=42)

def ask_bedrock_app_explainer(question: str) -> str:
    fallback = "ColdCircle uses deterministic countdown timers and AWS Step Functions rules to alert Contact 1 and then Contact 2 if you miss a check-in. It does not provide medical advice."
    try:
        client = boto3.client("bedrock-runtime", region_name="ap-south-1", endpoint_url=os.getenv("AWS_ENDPOINT_URL", "http://localhost:4566"), aws_access_key_id="test", aws_secret_access_key="test")
        resp = client.converse(modelId="anthropic.claude-3-haiku-20240307-v1:0", messages=[{"role": "user", "content": [{"text": f"Explain briefly how the ColdCircle check-in app works regarding: {question}. Never give medical advice."}]}])
        return resp["output"]["message"]["content"][0]["text"]
    except Exception:
        return fallback
