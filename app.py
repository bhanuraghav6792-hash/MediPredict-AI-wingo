import re
from collections import Counter
from io import BytesIO

import pandas as pd
import streamlit as st
from PIL import Image
try:
    import pytesseract
    OCR_AVAILABLE = True
except ImportError:
    pytesseract = None
    OCR_AVAILABLE = False

st.set_page_config(page_title="Tiranga History Analyzer", page_icon="ðŸ“Š", layout="wide")
st.title("ðŸ“Š Game History Analyzer")
st.caption("Screenshot se purane results extract karke descriptive statistics dikhata hai â€” next result ya betting prediction nahi.")

if "records" not in st.session_state:
    st.session_state.records = {}

def parse_ocr(text):
    found = []
    # OCR may place period, digit and Big/Small on separate lines; match nearby text.
    lines = [re.sub(r"\s+", " ", x).strip() for x in text.splitlines() if x.strip()]
    for i, line in enumerate(lines):
        m = re.search(r"(202\d{13,})", line)
        if not m:
            continue
        period = m.group(1)
        window = " ".join(lines[i:i+4])
        # Prefer a number near the period's row; OCR commonly reads it in the next line.
        tail = window[window.find(period) + len(period):]
        num_match = re.search(r"(?<!\d)([0-9])(?!\d)", tail)
        if not num_match:
            continue
        number = int(num_match.group(1))
        size = "Big" if number >= 5 else "Small"
        found.append({"Period": period, "Number": number, "Size": size})
    # Keep first occurrence of each period.
    dedup = {}
    for r in found:
        dedup[r["Period"]] = r
    return list(dedup.values())

uploaded = st.file_uploader("Game history screenshot upload karo", type=["png", "jpg", "jpeg", "webp"])
if uploaded:
    image = Image.open(BytesIO(uploaded.getvalue())).convert("RGB")
    st.image(image, caption="Uploaded screenshot", width=420)
    with st.spinner("Screenshot ka text read ho raha hai..."):
        try:
            ocr_text = pytesseract.image_to_string(image)
            extracted = parse_ocr(ocr_text)
            if extracted:
                added = 0
                for r in extracted:
                    if r["Period"] not in st.session_state.records:
                        st.session_state.records[r["Period"]] = r
                        added += 1
                st.success(f"{len(extracted)} rows read; {added} new rows added.")
            else:
                st.warning("Rows automatically read nahi ho paayi. Neeche OCR text dekhkar manual entry use kar sakte ho.")
            with st.expander("OCR text dekho"):
                st.text(ocr_text or "No text detected.")
        except Exception as e:
            st.error("OCR run nahi hua. Tesseract install/configure karo. Error: " + str(e))

st.subheader("Manual entry / OCR correction")
st.caption("Agar OCR galat ho, period aur number yahan enter karke add karo.")
with st.form("manual_entry"):
    c1, c2 = st.columns(2)
    period = c1.text_input("Period ID")
    number = c2.number_input("Number (0â€“9)", min_value=0, max_value=9, step=1)
    submitted = st.form_submit_button("Add result")
    if submitted:
        if period.strip():
            st.session_state.records[period.strip()] = {
                "Period": period.strip(),
                "Number": int(number),
                "Size": "Big" if number >= 5 else "Small",
            }
            st.success("Result added.")
        else:
            st.error("Period ID enter karo.")

if st.session_state.records:
    df = pd.DataFrame(st.session_state.records.values())
    df = df.sort_values("Period", ascending=False).reset_index(drop=True)
    st.divider()
    st.subheader("Extracted history")
    st.dataframe(df, use_container_width=True, hide_index=True)

    total = len(df)
    counts = df["Size"].value_counts()
    big = int(counts.get("Big", 0))
    small = int(counts.get("Small", 0))
    a, b, c = st.columns(3)
    a.metric("Total results", total)
    b.metric("Big (5â€“9)", f"{big} ({big/total:.1%})")
    c.metric("Small (0â€“4)", f"{small} ({small/total:.1%})")

    st.subheader("Number frequency")
    freq = df["Number"].value_counts().reindex(range(10), fill_value=0).sort_index()
    st.bar_chart(freq)

    st.subheader("Recent sequence (newest first)")
    st.write(" â†’ ".join(f'{r.Number} ({r.Size})' for r in df.head(20).itertuples()))

    if len(df) >= 2:
        newest_first = df["Size"].tolist()
        run = 1
        for x in newest_first[1:]:
            if x == newest_first[0]:
                run += 1
            else:
                break
        st.info(f"Latest same-size streak: {run} result(s) â€” {newest_first[0]}. This describes past data only; it does not indicate what comes next.")

    csv = df.to_csv(index=False).encode("utf-8")
    st.download_button("Download history as CSV", csv, "game_history.csv", "text/csv")
    if st.button("Clear all saved results"):
        st.session_state.records = {}
        st.rerun()
else:
    st.info("Abhi koi result saved nahi hai. Screenshot upload karo ya manual entry add karo.")

st.warning("Important: Past outcomes se agla random outcome reliably predict nahi hota. Is app mein betting tips, next-number prediction, ya stake recommendations nahi hain.")
