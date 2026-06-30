import streamlit as st
import sqlite3
import pandas as pd
import io
from collections import Counter

# --- تنظیمات اولیه ---
st.set_page_config(page_title="سامانه ارزیابی پیشنهاد", layout="wide")
conn = sqlite3.connect("kaizen_final.db", check_same_thread=False)

# --- ایجاد جداول ---
conn.execute("""CREATE TABLE IF NOT EXISTS proposals (
    id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT, name TEXT, 
    type TEXT, A REAL, D INTEGER, E INTEGER
)""")
conn.execute("""CREATE TABLE IF NOT EXISTS admin_coeffs (
    code TEXT PRIMARY KEY, C INTEGER, B REAL, F INTEGER
)""")
conn.commit()

# --- مقادیر ثابت ---
A_OPTIONS = {"نو و خلاقانه (1.1)": 1.1, "خلاقیت متوسط (1.0)": 1.0, "فاقد بداعت (0.4)": 0.4}
D_OPTIONS = {70: 70, 55: 55, 35: 35, 20: 20, 10: 10}
E_OPTIONS = {0: 0, 150: 150, 400: 400, 700: 700, 900: 900}
ASSESSORS = ["خانم جابری", "خانم منصوری", "خانم احمدپور", "آقای اسدزاده", "آقای نژادیان", "آقای صادق هراب", "آقای نیکزاد", "آقای نیک حال", "آقای شاملو", "آقای نور دادگر"]

# --- منطق محاسباتی ---
def get_best_mode(data_list):
    """انتخاب Mode با اولویت مقدار بزرگتر در صورت تساوی تکرار"""
    if not data_list: return 0
    counts = Counter(data_list)
    max_freq = max(counts.values())
    modes = [val for val, count in counts.items() if count == max_freq]
    return max(modes)

def calculate_total_score(group, coeff):
    types = group['type'].tolist()
    # تعیین نوع با اولویت کیفی
    final_type = "کیفی" if types.count("کیفی") >= types.count("کمی") else "کمی"
    
    # تعیین شاخص‌ها بر اساس Mode (بزرگتر در صورت تساوی)
    m_A = get_best_mode(group['A'].tolist())
    m_D = get_best_mode(group['D'].tolist())
    m_E = get_best_mode(group['E'].tolist()) if final_type == "کیفی" else 0
    
    C, B, F = coeff.iloc[0]['C'], coeff.iloc[0]['B'], coeff.iloc[0]['F']
    total = m_A * (C + m_D + m_E + F) * B
    return final_type, m_A, m_D, m_E, total

# --- استایل ---
st.markdown("""
<style>
    .header-box { background: linear-gradient(135deg, #1e3a8a, #3b82f6); color: white; padding: 20px; border-radius: 10px; text-align: center; margin-bottom: 20px; }
    .main-card { background: white; padding: 25px; border-radius: 15px; box-shadow: 0 4px 10px rgba(0,0,0,0.1); }
</style>
""", unsafe_allow_html=True)

# --- اینترفیس ---
page = st.sidebar.radio("پنل کاربری", ["ارزیاب", "دبیر جلسه"])

if page == "ارزیاب":
    st.markdown('<div class="header-box"><h1>پنل ارزیابی پیشنهاد</h1></div>', unsafe_allow_html=True)
    col1, col2 = st.columns(2)
    with col1: code = st.text_input("کد پیشنهاد (۴ رقم)", max_chars=4)
    with col2: p_type = st.selectbox("نوع پیشنهاد", ["کیفی", "کمی"], index=None)

    with st.form("eval_form", clear_on_submit=True):
        c1, c2 = st.columns(2)
        with c1:
            assessor = st.selectbox("نام ارزیاب", ASSESSORS)
            a_sel = st.selectbox("ضریب خلاقیت A", list(A_OPTIONS.keys()))
        with c2:
            d_sel = st.selectbox("تاثیر پیشنهاد D", list(D_OPTIONS.keys()))
            e_sel = st.selectbox("کیفیت و اثربخشی E", list(E_OPTIONS.keys())) if p_type == "کیفی" else 0
        
        if st.form_submit_button("ثبت"):
            if code and len(code) == 4 and p_type:
                conn.execute("INSERT INTO proposals (code, name, type, A, D, E) VALUES (?,?,?,?,?,?)", 
                             (code, assessor, p_type, A_OPTIONS[a_sel], d_sel, e_sel if p_type=="کیفی" else 0))
                conn.execute("INSERT OR IGNORE INTO admin_coeffs (code, C, B, F) VALUES (?, 0, 1.0, 0)", (code,))
                conn.commit()
                st.success("ثبت شد!")
            else: st.error("کد ۴ رقمی و نوع پیشنهاد الزامی است.")

else:
    st.markdown('<div class="header-box"><h1>پنل دبیرخانه</h1></div>', unsafe_allow_html=True)
    st.subheader("ویرایش ضرایب مدیریتی")
    df_c = pd.read_sql("SELECT * FROM admin_coeffs", conn)
    edited = st.data_editor(df_c, hide_index=True, use_container_width=True)
    if st.button("ذخیره ضرایب"):
        edited.to_sql("admin_coeffs", conn, if_exists="replace", index=False)
        st.success("ضرایب ذخیره شد.")

    if st.button("تولید اکسل نهایی"):
        df_p = pd.read_sql("SELECT * FROM proposals", conn)
        report = []
        for code in df_p['code'].unique():
            group = df_p[df_p['code'] == code]
            coeff = pd.read_sql(f"SELECT * FROM admin_coeffs WHERE code='{code}'", conn)
            if not coeff.empty:
                ft, mA, mD, mE, tot = calculate_total_score(group, coeff)
                report.append({"کد": code, "نوع": ft, "Mode_A": mA, "Mode_D": mD, "Mode_E": mE, "امتیاز نهایی": tot})
        
        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer) as writer:
            df_p.to_excel(writer, sheet_name='خام', index=False)
            pd.DataFrame(report).to_excel(writer, sheet_name='گزارش نهایی', index=False)
        st.download_button("دانلود فایل گزارش", data=buffer.getvalue(), file_name="Report.xlsx")

conn.close()

