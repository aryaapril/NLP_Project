"""Executive Intelligence Dashboard — Tesla AI CEO Agent."""

import json, os, sqlite3, base64
from io import StringIO
import pandas as pd
import streamlit as st
import config

st.set_page_config(page_title="Tesla AI CEO", page_icon="T", layout="wide", initial_sidebar_state="expanded")

# Helper function to convert local image to base64 so HTML can read it natively
@st.cache_data
def get_base64_image(image_path):
    try:
        with open(image_path, "rb") as img_file:
            return base64.b64encode(img_file.read()).decode()
    except FileNotFoundError:
        return ""

b64_logo = get_base64_image("T_logo.png")

# Dynamically generate the HTML image tags using the encoded file
if b64_logo:
    TESLA_T_SMALL = f'<img src="data:image/png;base64,{b64_logo}" style="height:40px;">'
    TESLA_T_BIG = f'<img src="data:image/png;base64,{b64_logo}" style="height:100px;">'
else:
    # Failsafe just in case the file name is wrong
    TESLA_T_SMALL = '<div style="color:red;">Logo Missing</div>'
    TESLA_T_BIG = '<div style="color:red;">Logo Missing</div>'

# ================================================================ theme ==
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');
:root{--r:#E82127;--rd:#3d1a1a;--g:#3fb950;--gd:#0d2417;--a:#d29922;--ad:#2d2007;
      --bl:#58a6ff;--p:#6e40c9;--bg:#0d1117;--sf:#161b22;--bd:#21262d;--tx:#e6edf3;--mt:#8b949e;--ft:#6e7681;}
html,body,[class*="css"]{font-family:'Inter',sans-serif;}
.stApp{background:var(--bg);}
section[data-testid="stSidebar"]{background:var(--sf);border-right:1px solid var(--bd);}
[data-testid="stMetric"]{background:var(--sf);border:1px solid var(--bd);border-radius:10px;padding:16px 20px;}
[data-testid="stMetricLabel"]{color:var(--mt);font-size:.72rem;text-transform:uppercase;letter-spacing:.06em;}
[data-testid="stMetricValue"]{color:var(--tx);font-size:1.5rem;font-weight:600;}
h1{font-size:1.4rem!important;font-weight:600!important;color:var(--tx)!important;}
h2{font-size:1.05rem!important;font-weight:500!important;color:var(--mt)!important;margin-top:1.5rem!important;}
hr{border-color:var(--bd)!important;}
.cd{background:var(--sf);border:1px solid var(--bd);border-left:3px solid var(--r);border-radius:10px;padding:18px 22px;margin-bottom:12px;}
.cd-g{border-left-color:var(--g);} .cd-a{border-left-color:var(--a);} .cd-p{border-left-color:var(--p);}
.bg{display:inline-block;font-family:'JetBrains Mono',monospace;font-size:.63rem;font-weight:500;padding:2px 8px;border-radius:4px;margin-right:5px;text-transform:uppercase;letter-spacing:.06em;}
.bg-h{background:var(--rd);color:#ff7b72;border:1px solid var(--r);}
.bg-m{background:var(--ad);color:#e3b341;border:1px solid var(--a);}
.bg-l{background:var(--gd);color:#56d364;border:1px solid var(--g);}
.bg-r{background:var(--gd);color:#56d364;border:1px solid var(--g);}
.bg-f{background:var(--rd);color:#ff7b72;border:1px solid var(--r);}
.bg-e{background:#1e1040;color:#bc8cff;border:1px solid var(--p);}
.bg-x{background:var(--sf);color:var(--mt);border:1px solid var(--bd);}
.tm{color:var(--mt);font-size:.85rem;line-height:1.6;} .tc{font-family:'JetBrains Mono',monospace;font-size:.72rem;color:var(--mt);}
.tt{font-weight:600;font-size:.98rem;color:var(--tx);margin:8px 0 4px;}
.desc{color:#c9d1d9;font-size:.87rem;line-height:1.65;margin-top:8px;}
.fd{background:var(--sf);border:1px solid var(--bd);border-radius:10px;padding:4px 0;max-height:420px;overflow-y:auto;}
.fi{padding:10px 16px;border-bottom:1px solid var(--bd);font-size:.84rem;line-height:1.5;} .fi:last-child{border-bottom:none;} .fi a{color:var(--bl);text-decoration:none;}
.br{background:var(--sf);border:1px solid var(--bd);border-radius:10px;padding:24px 28px;margin-bottom:16px;font-size:.92rem;line-height:1.75;color:#c9d1d9;}
.bl{font-family:'JetBrains Mono',monospace;font-size:.68rem;text-transform:uppercase;letter-spacing:.1em;margin-bottom:12px;font-weight:500;}
.stProgress > div > div{background:var(--r)!important;} [data-baseweb="progress-bar"] div{background:var(--r)!important;}
[data-testid="stExpander"]{border:1px solid var(--bd)!important;border-radius:8px!important;}
.ph{padding-bottom:16px;border-bottom:1px solid var(--bd);margin-bottom:22px;}
.ph-t{font-size:1.3rem;font-weight:600;color:var(--tx);letter-spacing:-.02em;}
.ph-s{font-size:.75rem;color:var(--ft);font-family:'JetBrains Mono',monospace;margin-top:2px;}
.logo{display:flex;align-items:center;gap:10px;padding:14px 0 18px;border-bottom:1px solid var(--bd);margin-bottom:14px;}
.logo-sub{font-size:.68rem;color:var(--ft);font-family:'JetBrains Mono',monospace;margin-top:4px;}
.st-ok{color:var(--g);font-family:'JetBrains Mono',monospace;font-size:.72rem;}
.st-no{color:var(--r);font-family:'JetBrains Mono',monospace;font-size:.72rem;}
.sg{text-align:center;padding:16px;background:var(--sf);border:1px solid var(--bd);border-radius:10px;}
.sv{font-size:2rem;font-weight:700;margin:8px 0 4px;}
.hero{display:flex;align-items:center;gap:20px;padding:30px 0 20px;}
.hero-text{font-family:'Inter',sans-serif;font-size:2.2rem;font-weight:700;color:var(--tx);letter-spacing:.15em;text-transform:uppercase;}
</style>
""", unsafe_allow_html=True)

# ============================================================ loaders ==
@st.cache_data
def load_json(p):
    try:
        with open(p) as f: return json.load(f)
    except FileNotFoundError: return None
@st.cache_data
def db_stats():
    db=sqlite3.connect(config.CLEAN_DB); n=db.execute("SELECT COUNT(*) FROM documents_clean").fetchone()[0]; s=db.execute("SELECT COUNT(DISTINCT source) FROM documents_clean").fetchone()[0]
    try: l=db.execute("SELECT MAX(collected_at) FROM documents_clean").fetchone()[0]
    except: l=db.execute("SELECT MAX(published_at) FROM documents_clean").fetchone()[0]
    db.close(); return n,s,(l or "")[:10]
@st.cache_data
def recent_news(n=14):
    db=sqlite3.connect(config.CLEAN_DB); r=db.execute("SELECT title,url,published_at,source FROM documents_clean WHERE source_type='news' AND published_at!='' ORDER BY published_at DESC LIMIT ?",(n,)).fetchall(); db.close(); return r
@st.cache_data
def competitor_news():
    db=sqlite3.connect(config.CLEAN_DB); kw=['Waymo','BYD','Rivian','Lucid','NIO','Volkswagen','Ford','GM','Hyundai','Zeekr','Xpeng']
    c=" OR ".join(f"title LIKE '%{k}%'" for k in kw); r=db.execute(f"SELECT title,url,published_at FROM documents_clean WHERE source_type='news' AND ({c}) ORDER BY published_at DESC LIMIT 8").fetchall(); db.close(); return r
@st.cache_data
def company_announcements():
    db=sqlite3.connect(config.CLEAN_DB)
    r=db.execute("SELECT title,url,published_at FROM documents_clean WHERE source='sec_edgar' ORDER BY published_at DESC LIMIT 8").fetchall()
    db.close(); return r
@st.cache_data
def company_blurb():
    db=sqlite3.connect(config.CLEAN_DB); r=db.execute("SELECT content FROM documents_clean WHERE source='wikipedia' LIMIT 1").fetchone(); db.close(); return r[0] if r else ""
@st.cache_data
def price_df():
    db=sqlite3.connect(config.CLEAN_DB); r=db.execute("SELECT content FROM documents_clean WHERE source_type='market' LIMIT 1").fetchone(); db.close()
    if not r: return None
    try: df=pd.read_csv(StringIO(r[0])); df["Date"]=pd.to_datetime(df["Date"]); return df.set_index("Date")
    except: return None
@st.cache_data
def source_breakdown():
    db=sqlite3.connect(config.CLEAN_DB); r=db.execute("SELECT source, COUNT(*) FROM documents_clean GROUP BY source ORDER BY 2 DESC").fetchall(); db.close(); return r

# ============================================================ helpers ==
BGC={"High":"bg-h","Medium":"bg-m","Low":"bg-l","Rising":"bg-r","Falling":"bg-f","Emerging":"bg-e"}
CDC={"High":"cd","Medium":"cd cd-a","Low":"cd cd-g"}
TDC={"Rising":"cd cd-g","Falling":"cd","Emerging":"cd cd-p"}
SENT_MAP={"Bullish":"Positive","Bearish":"Negative","Neutral":"Neutral"}  # normalize StockTwits labels
def bdg(l): return f'<span class="bg {BGC.get(l,"bg-m")}">{l}</span>'
def get_desc(item): return item.get("description",item.get("rationale",""))
def conf_bar(c):
    try: v=min(max(float(c),0),1); st.progress(v); st.markdown(f'<div class="tc">Confidence {v:.0%}</div>',unsafe_allow_html=True)
    except: pass
def ev_exp(ev):
    if not ev: return
    with st.expander(f"{len(ev)} supporting source{'s' if len(ev)>1 else ''}"):
        for e in ev:
            t,u=e.get("title",""),e.get("url","")
            lnk=f"[{t[:85]}]({u})" if u else t[:85]
            st.markdown(f"- `{e.get('source','')}` {e.get('date','n/a')} — {lnk}")
def ph(title,sub=""):
    st.markdown(f'<div class="ph"><div class="ph-t">{title}</div>{"<div class=ph-s>"+sub+"</div>" if sub else ""}</div>',unsafe_allow_html=True)
def sent_bar(label, count, total, color):
    pct = count/(total or 1)*100
    st.markdown(f'<div style="margin:8px 0"><div style="display:flex;justify-content:space-between;margin-bottom:4px"><span class="tm">{label}</span><span style="color:var(--tx);font-weight:600">{count} ({pct:.0f}%)</span></div><div style="background:var(--bd);border-radius:4px;height:8px;overflow:hidden"><div style="background:{color};height:100%;width:{pct}%;border-radius:4px"></div></div></div>',unsafe_allow_html=True)

# ============================================================ data ==
intel=load_json("data/intelligence.json") or {}
recs=load_json("data/recommendations.json") or []
brief=load_json("data/briefing.json") or {}
senti=load_json("data/sentiment.json") or {}

# ============================================================ sidebar ==
st.sidebar.markdown(f'<div class="logo"><div>{TESLA_T_SMALL}<div class="logo-sub">AI CEO Intelligence Agent</div></div></div>',unsafe_allow_html=True)
SECTIONS=["Company Overview","Market Intelligence","Opportunity Monitor","Risk Monitor","Trend Monitor","Sentiment Analysis","Recommendations","CEO Briefing"]
section=st.sidebar.radio("Navigation",SECTIONS,label_visibility="collapsed")
st.sidebar.markdown("<hr style='border-color:#21262d;margin:16px 0 12px;'>",unsafe_allow_html=True)
if os.path.exists("data/intelligence.json"): st.sidebar.markdown('<div class="st-ok">Pipeline data ready</div>',unsafe_allow_html=True)
else: st.sidebar.markdown('<div class="st-no">No pipeline data</div>',unsafe_allow_html=True)
if st.sidebar.button("Run Analysis",use_container_width=True,help="Re-run analysis on existing data"):
    st.cache_data.clear()
    with st.spinner("Running analysis pipeline…"):
        from run_pipeline import run_analysis; run_analysis()
    st.rerun()
try:
    nd,ns,lu=db_stats()
    st.sidebar.markdown(f'<div class="tc" style="line-height:1.9;padding:8px 0">DOCS {nd}  SOURCES {ns}<br>UPDATED {lu}</div>',unsafe_allow_html=True)
except: pass

# ================================================= 1. COMPANY OVERVIEW ==
if section=="Company Overview":
    # hero banner with big Tesla logo
    st.markdown(f'<div class="hero">{TESLA_T_BIG}<div><div class="hero-text">Tesla</div><div class="tc">AI CEO Intelligence Agent — Automotive & Energy — NASDAQ: TSLA</div></div></div>',unsafe_allow_html=True)
    st.markdown("---")
    try:
        nd,ns,lu=db_stats()
        c1,c2,c3,c4=st.columns(4)
        c1.metric("Company","Tesla, Inc."); c2.metric("Industry","Automotive / Energy")
        c3.metric("Documents",nd); c4.metric("Sources",ns)
    except: st.info("Run the pipeline.")
    st.markdown("---")
    col1,col2=st.columns([2,1],gap="large")
    with col1:
        st.markdown("## TSLA Share Price")
        pdf=price_df()
        if pdf is not None and "Close" in pdf.columns:
            st.line_chart(pdf["Close"],color="#E82127")
            latest=pdf["Close"].iloc[-1]; first=pdf["Close"].iloc[0]; chg=((latest-first)/first)*100
            trend_status="Bullish" if chg>5 else ("Bearish" if chg<-5 else "Neutral")
            trend_color="var(--g)" if trend_status=="Bullish" else ("var(--r)" if trend_status=="Bearish" else "var(--a)")
            m1,m2,m3,m4=st.columns(4)
            m1.metric("Latest Close",f"${latest:.2f}"); m2.metric("Period Change",f"{chg:+.1f}%"); m3.metric("Period High",f"${pdf['Close'].max():.2f}")
            m4.markdown(f'<div class="sg"><div class="tc">STOCK TREND</div><div class="sv" style="color:{trend_color}">{trend_status}</div></div>',unsafe_allow_html=True)
        b=company_blurb()
        if b:
            st.markdown("## Company Profile")
            st.markdown(f'<div class="cd cd-p"><div class="tc" style="margin-bottom:10px">SOURCE: WIKIPEDIA</div><div class="desc">{b[:1500]} …</div></div>',unsafe_allow_html=True)
    with col2:
        st.markdown("## Data Sources")
        try:
            for src,cnt in source_breakdown():
                st.markdown(f'<div style="display:flex;justify-content:space-between;padding:4px 0;border-bottom:1px solid var(--bd)"><span class="tm">{src}</span><span style="color:var(--tx);font-weight:600">{cnt}</span></div>',unsafe_allow_html=True)
        except: pass
        ov=senti.get("overall")
        if ov:
            st.markdown("## Market Sentiment")
            col={"Positive":"var(--g)","Negative":"var(--r)","Mixed":"var(--a)"}.get(ov,"var(--mt)")
            st.markdown(f'<div class="sg"><div class="tc">OVERALL SENTIMENT</div><div class="sv" style="color:{col}">{ov}</div><div class="tc">{senti.get("total_articles",0)} articles analyzed</div></div>',unsafe_allow_html=True)
        trends=intel.get("trends",[])
        if trends:
            st.markdown("## Key Trends")
            for t in trends[:3]:
                st.markdown(f'{bdg(t.get("direction",""))} **{t.get("title","")}**',unsafe_allow_html=True)

# ========================================= 2. MARKET INTELLIGENCE ==
elif section=="Market Intelligence":
    ph("Market Intelligence","Recent news — competitor activity — emerging technologies — company announcements")
    # Row 1: News + Competitors
    c1,c2=st.columns(2,gap="large")
    with c1:
        st.markdown("## Recent News")
        nw=recent_news()
        if nw:
            h='<div class="fd">'
            for t,u,d,s in nw: h+=f'<div class="fi"><span class="tc" style="margin-right:8px">{d}</span><a href="{u}" target="_blank">{(t or "")[:90]}</a></div>'
            h+='</div>'; st.markdown(h,unsafe_allow_html=True)
    with c2:
        st.markdown("## Competitor Activities")
        cn=competitor_news()
        if cn:
            h='<div class="fd">'
            for t,u,d in cn: h+=f'<div class="fi"><span class="tc" style="margin-right:8px">{d}</span><a href="{u}" target="_blank">{(t or "")[:90]}</a></div>'
            h+='</div>'; st.markdown(h,unsafe_allow_html=True)
        else: st.markdown('<div class="cd"><span class="tm">No competitor mentions found.</span></div>',unsafe_allow_html=True)
    # Row 2: Emerging Technologies + Company Announcements
    c3,c4=st.columns(2,gap="large")
    with c3:
        st.markdown("## Emerging Technologies")
        trends=intel.get("trends",[])
        if trends:
            for t in trends:
                d=t.get("direction",""); desc=get_desc(t)
                st.markdown(f'<div class="{TDC.get(d,"cd cd-p")}">{bdg(d)}<div class="tt">{t.get("title","")}</div><div class="tm">{desc[:200]}</div></div>',unsafe_allow_html=True)
        else: st.info("Run pipeline for trend data.")
    with c4:
        st.markdown("## Company Announcements")
        ca=company_announcements()
        if ca:
            h='<div class="fd">'
            for t,u,d in ca: h+=f'<div class="fi"><span class="tc" style="margin-right:8px">{d}</span><a href="{u}" target="_blank">{(t or "")[:90]}</a></div>'
            h+='</div>'; st.markdown(h,unsafe_allow_html=True)
        else: st.info("No SEC filings found.")

# ======================================== 3. OPPORTUNITY MONITOR ==
elif section=="Opportunity Monitor":
    ph("Opportunity Monitor","Evidence-cited strategic opportunities")
    if not intel.get("opportunities"): st.info("Run the pipeline.")
    for o in intel.get("opportunities",[]):
        imp=o.get("impact","Medium"); desc=get_desc(o)
        st.markdown(f'<div class="{CDC.get(imp,"cd")}">{bdg(imp)}<div class="tt">{o.get("title","")}</div><div class="desc">{desc}</div></div>',unsafe_allow_html=True)
        conf_bar(o.get("confidence")); ev_exp(o.get("evidence",[])); st.markdown("")

# ============================================= 4. RISK MONITOR ==
elif section=="Risk Monitor":
    ph("Risk Monitor","Regulatory — competitive — operational — safety")
    if not intel.get("risks"): st.info("Run the pipeline.")
    for r in intel.get("risks",[]):
        sev=r.get("severity","Medium"); cat=r.get("category",""); desc=get_desc(r)
        st.markdown(f'<div class="{CDC.get(sev,"cd")}">{bdg(sev)} <span class="bg bg-x">{cat}</span><div class="tt">{r.get("title","")}</div><div class="desc">{desc}</div></div>',unsafe_allow_html=True)
        conf_bar(r.get("confidence")); ev_exp(r.get("evidence",[])); st.markdown("")

# ============================================ 5. TREND MONITOR ==
elif section=="Trend Monitor":
    ph("Trend Monitor","Technology — market — regulatory — industry trends")
    trends=intel.get("trends",[])
    if not trends: st.info("Run the pipeline.")
    else:
        rising=sum(1 for t in trends if t.get("direction")=="Rising")
        falling=sum(1 for t in trends if t.get("direction")=="Falling")
        emerging=sum(1 for t in trends if t.get("direction")=="Emerging")
        c1,c2,c3=st.columns(3)
        c1.markdown(f'<div class="sg" style="border-left:3px solid var(--g);border-radius:10px"><div class="tc">RISING</div><div class="sv" style="color:var(--g);font-size:1.8rem">{rising}</div></div>',unsafe_allow_html=True)
        c2.markdown(f'<div class="sg" style="border-left:3px solid var(--r);border-radius:10px"><div class="tc">FALLING</div><div class="sv" style="color:var(--r);font-size:1.8rem">{falling}</div></div>',unsafe_allow_html=True)
        c3.markdown(f'<div class="sg" style="border-left:3px solid var(--p);border-radius:10px"><div class="tc">EMERGING</div><div class="sv" style="color:var(--p);font-size:1.8rem">{emerging}</div></div>',unsafe_allow_html=True)
        st.markdown("")
        for t in trends:
            d=t.get("direction",""); desc=get_desc(t)
            st.markdown(f'<div class="{TDC.get(d,"cd cd-p")}">{bdg(d)}<div class="tt">{t.get("title","")}</div><div class="desc">{desc}</div></div>',unsafe_allow_html=True)
            conf_bar(t.get("confidence")); ev_exp(t.get("evidence",[])); st.markdown("")

# ====================================== 6. SENTIMENT ANALYSIS ==
elif section=="Sentiment Analysis":
    ph("Sentiment Analysis","News sentiment — public sentiment — sentiment trends")
    if not senti: st.warning("Run the pipeline first.")
    else:
        # normalize StockTwits: Bullish->Positive, Bearish->Negative
        raw_sc=senti.get("stocktwits",{})
        sc={"Positive":raw_sc.get("Bullish",0),"Negative":raw_sc.get("Bearish",0),"Neutral":raw_sc.get("Neutral",0)}
        nc=senti.get("news_counts",{})
        pub_total=sum(sc.values()); news_total=sum(nc.values())
        pub_label="Positive" if sc["Positive"]>sc["Negative"] else ("Negative" if sc["Negative"]>sc["Positive"] else "Neutral")
        pub_color="var(--g)" if pub_label=="Positive" else ("var(--r)" if pub_label=="Negative" else "var(--a)")
        news_label="Positive" if nc.get("Positive",0)>nc.get("Negative",0) else ("Negative" if nc.get("Negative",0)>nc.get("Positive",0) else "Neutral")
        news_color="var(--g)" if news_label=="Positive" else ("var(--r)" if news_label=="Negative" else "var(--a)")
        ov=senti.get("overall","Mixed"); ov_color={"Positive":"var(--g)","Negative":"var(--r)","Mixed":"var(--a)"}.get(ov,"var(--mt)")
        # gauges
        g1,g2,g3,g4=st.columns(4)
        g1.markdown(f'<div class="sg"><div class="tc">PUBLIC SENTIMENT</div><div class="sv" style="color:{pub_color}">{pub_label}</div><div class="tc">{pub_total} messages</div></div>',unsafe_allow_html=True)
        g2.markdown(f'<div class="sg"><div class="tc">NEWS SENTIMENT</div><div class="sv" style="color:{news_color}">{news_label}</div><div class="tc">{news_total} headlines</div></div>',unsafe_allow_html=True)
        g3.markdown(f'<div class="sg"><div class="tc">OVERALL</div><div class="sv" style="color:{ov_color}">{ov}</div></div>',unsafe_allow_html=True)
        g4.markdown(f'<div class="sg"><div class="tc">ARTICLES ANALYZED</div><div class="sv" style="color:var(--tx)">{senti.get("total_articles",0)}</div></div>',unsafe_allow_html=True)
        st.markdown("---")
        col1,col2=st.columns(2,gap="large")
        with col1:
            st.markdown("## Public Sentiment")
            sent_bar("Positive",sc["Positive"],pub_total,"#3fb950")
            sent_bar("Negative",sc["Negative"],pub_total,"#E82127")
            sent_bar("Neutral",sc["Neutral"],pub_total,"#d29922")
        with col2:
            st.markdown("## News Sentiment")
            sent_bar("Positive",nc.get("Positive",0),news_total,"#3fb950")
            sent_bar("Negative",nc.get("Negative",0),news_total,"#E82127")
            sent_bar("Neutral",nc.get("Neutral",0),news_total,"#d29922")
        st.markdown("## Sentiment Trend Over Time")
        tr=senti.get("news_trend")
        if tr:
            tdf=pd.DataFrame(tr); tdf["date"]=pd.to_datetime(tdf["date"])
            st.line_chart(tdf.set_index("date")["score"],color="#E82127")
            st.markdown('<div class="tc">Score: +1 positive — 0 neutral — -1 negative (daily average from FinBERT)</div>',unsafe_allow_html=True)

# =========================================== 7. RECOMMENDATIONS ==
elif section=="Recommendations":
    ph("Strategic Recommendations","AI-generated — evidence-grounded")
    if not recs: st.info("Run the pipeline.")
    for i,r in enumerate(recs,1):
        pri=r.get("priority","Medium"); rl=r.get("risk_level",""); ei=r.get("expected_impact","")
        st.markdown(f'<div class="{CDC.get(pri,"cd")}">{bdg(pri)} <span class="bg bg-x">Risk: {rl}</span><div class="tt">{i}. {r.get("recommendation","")}</div><div class="desc"><strong style="color:var(--mt)">Expected impact:</strong> {ei}</div></div>',unsafe_allow_html=True)
        ev_exp(r.get("supporting_evidence",[])); st.markdown("")

# ============================================== 8. CEO BRIEFING ==
elif section=="CEO Briefing":
    ph("CEO Briefing","Executive summary")
    if not brief: st.warning("Run the pipeline first.")
    else:
        st.markdown(f'''
        <div class="br" style="border-left:3px solid var(--r)"><div class="bl" style="color:var(--r)">What happened</div>{brief.get("what_happened","—")}</div>
        <div class="br" style="border-left:3px solid var(--a)"><div class="bl" style="color:var(--a)">Why it matters</div>{brief.get("why_it_matters","—")}</div>
        <div class="br" style="border-left:3px solid var(--g)"><div class="bl" style="color:var(--g)">What management should do next</div>{brief.get("what_to_do_next","—")}</div>
        ''',unsafe_allow_html=True)
