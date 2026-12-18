"""Customer Segment Persona Builder: pandas does the maths, Groq writes the text."""
import json
import os

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from groq import APIConnectionError, APIError, AuthenticationError, Groq, RateLimitError

# ---------- AI settings and prompts ----------
MODEL = "openai/gpt-oss-20b"
REASONING_EFFORT = "low"
MAX_COMPLETION_TOKENS = 4000  # reasoning tokens count towards this limit

SYSTEM_PROMPT = """You are a careful marketing copywriter for an Indian retail business.
You write text only. You never score customers, assign segments or calculate statistics.
Rules:
- No stereotypes or assumptions about gender, religion, region, age, caste or income class.
- City tier is a location category, not a personality trait.
- No false urgency or pressure tactics.
- Do not invent statistics, facts, prices or customer details. Use only the data given.
- Reply with raw JSON only: no markdown, no code fences, no commentary."""

PERSONA_PROMPT = """Below are aggregate statistics for customer segments. Spend is in INR.
For EACH segment in the data, write one object in a JSON list with exactly these keys:
"segment": the segment name, copied exactly from the data
"persona_name": a short neutral name based on buying behaviour
"persona": 2 to 3 sentences describing buying behaviour
"offers": a list of exactly 2 campaign offer strings
"sms": one promotional SMS of at most 160 characters, including spaces
Return only the JSON list.

SEGMENT DATA:
{segments_json}"""

# ---------- Business rules ----------
# (threshold, score) pairs, checked in order
R_THRESHOLDS = [(30, 4), (90, 3), (180, 2)]           # recency_days <= threshold
F_THRESHOLDS = [(12, 4), (6, 3), (2, 2)]              # orders_12m >= threshold
M_THRESHOLDS = [(50000, 4), (20000, 3), (5000, 2)]    # spend_12m >= threshold
MIN_SEGMENT_SIZE = 5
SMS_LIMIT = 160
SEGMENTS = ["Champions", "Loyal", "At Risk", "Lost"]
CITY_TIERS = ["Tier 1", "Tier 2", "Tier 3"]
REQUIRED_COLUMNS = ["customer_id", "city_tier", "last_purchase_date",
                    "orders_12m", "spend_12m", "top_category"]
URGENCY_PHRASES = ["hurry", "last chance", "only today", "today only", "ends tonight",
                   "ends today", "limited time", "limited period", "act now",
                   "don't miss", "while stocks last", "before it's too late"]
SAMPLE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "data", "customer_purchases.csv")


# ---------- Data ----------
def get_api_key():
    load_dotenv()
    try:
        key = st.secrets.get("GROQ_API_KEY")
    except Exception:  # secrets.toml may not exist
        key = None
    return key or os.getenv("GROQ_API_KEY")


def stop_with(message):
    st.error(message)
    st.stop()


def read_csv(source):
    try:
        df = pd.read_csv(source, dtype=str, encoding="utf-8-sig")
    except pd.errors.EmptyDataError:
        stop_with("The file is empty.")
    except FileNotFoundError:
        stop_with("Sample data not found. Run: python generate_data.py")
    except Exception as exc:
        stop_with(f"Could not read the CSV file: {exc}")
    df.columns = df.columns.str.strip().str.lower()
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        stop_with(f"Missing required column(s): {', '.join(missing)}")
    if df.empty:
        stop_with("The file has a header but no data rows.")
    return df[REQUIRED_COLUMNS]


def clean_data(raw):
    df = raw.copy()
    for col in REQUIRED_COLUMNS:
        df[col] = df[col].fillna("").str.strip()

    orders = pd.to_numeric(df["orders_12m"], errors="coerce")
    spend = pd.to_numeric(df["spend_12m"], errors="coerce")
    # blanks, text, infinity and fractional order counts are invalid
    invalid = (orders.isna() | spend.isna() | orders.abs().eq(float("inf"))
               | spend.abs().eq(float("inf")) | (orders.notna() & (orders % 1 != 0)))
    negative = ~invalid & ((orders < 0) | (spend < 0))
    no_id = df["customer_id"].eq("")
    for mask, label in [(invalid, "invalid numbers"), (negative, "negative values"),
                        (no_id & ~invalid & ~negative, "a blank customer_id")]:
        if mask.any():
            st.warning(f"Excluded {mask.sum()} row(s) with {label}.")
    df["orders_12m"], df["spend_12m"] = orders, spend
    df = df[~(invalid | negative | no_id)]

    duplicate = df["customer_id"].duplicated()  # the first occurrence is kept
    if duplicate.any():
        st.warning(f"Excluded {duplicate.sum()} row(s) with a duplicate customer_id "
                   "(first occurrence kept).")
    df = df[~duplicate].copy()
    if df.empty:
        stop_with("No valid rows remain after validation.")

    text_dates = df["last_purchase_date"]
    df["last_purchase_date"] = pd.to_datetime(text_dates, format="%Y-%m-%d", errors="coerce")
    bad_dates = df["last_purchase_date"].isna() & text_dates.ne("")
    if bad_dates.any():
        st.warning(f"{bad_dates.sum()} unparseable date(s), expected YYYY-MM-DD. "
                   "These rows are kept with R = 1.")
    if text_dates.eq("").any():
        st.info(f"{text_dates.eq('').sum()} row(s) have no purchase date (R = 1).")

    unknown_tier = ~df["city_tier"].isin(CITY_TIERS)
    if unknown_tier.any():
        st.warning(f"{unknown_tier.sum()} row(s) have an unrecognised city_tier, "
                   "shown as 'Unknown'.")
        df.loc[unknown_tier, "city_tier"] = "Unknown"
    df.loc[df["top_category"].eq(""), "top_category"] = "Unknown"
    df["orders_12m"] = df["orders_12m"].astype(int)
    return df.reset_index(drop=True)


# ---------- RFM and segments (pandas only) ----------
def score_at_least(value, thresholds):
    return next((score for limit, score in thresholds if value >= limit), 1)


def score_recency(days):
    if pd.isna(days):
        return 1
    return next((score for limit, score in R_THRESHOLDS if days <= limit), 1)


def assign_segment(row):
    r, f, m = row["R"], row["F"], row["M"]
    if row["orders_12m"] == 0:
        return "Lost"
    if r >= 3 and f >= 3 and m >= 3:
        return "Champions"
    if r >= 3 and f >= 2:
        return "Loyal"
    if r == 1 and f <= 2 and m <= 2:
        return "Lost"
    return "At Risk"


def add_segments(df):
    df = df.copy()
    df["recency_days"] = (df["last_purchase_date"].max() - df["last_purchase_date"]).dt.days
    df["R"] = df["recency_days"].apply(score_recency)
    df["F"] = df["orders_12m"].apply(score_at_least, thresholds=F_THRESHOLDS)
    df["M"] = df["spend_12m"].apply(score_at_least, thresholds=M_THRESHOLDS)
    df["segment"] = df.apply(assign_segment, axis=1)
    return df


def rounded(value):
    return None if pd.isna(value) else round(float(value), 1)  # NaN is not valid JSON


def summarise(df):
    total_customers, total_spend = len(df), df["spend_12m"].sum()
    rows = []
    for name in SEGMENTS:
        group = df[df["segment"] == name]
        count, spend = len(group), group["spend_12m"].sum()
        category, tiers = None, {}
        if count:
            counts = group["top_category"].value_counts()
            # a category held by only one person is not reported
            category = counts.index[0][:40] if counts.iloc[0] > 1 else "Mixed"
            mix = group["city_tier"].value_counts(normalize=True).sort_index()
            tiers = {tier: round(share * 100, 1) for tier, share in mix.items()}
        rows.append({
            "segment": name,
            "customer_count": count,
            "share_of_customers": rounded(count / total_customers * 100),
            "total_spend": rounded(spend),
            "share_of_spend": rounded(spend / total_spend * 100) if total_spend else 0.0,
            "avg_spend": rounded(group["spend_12m"].mean()),
            "avg_orders": rounded(group["orders_12m"].mean()),
            "avg_recency_days": rounded(group["recency_days"].mean()),
            "top_category": category,
            "city_tier_mix": tiers,
        })
    return rows


# ---------- AI ----------
def build_payload(summary):
    """Aggregates for large-enough segments only. No rows, IDs or raw CSV."""
    eligible = [dict(s) for s in summary if s["customer_count"] >= MIN_SEGMENT_SIZE]
    customers = sum(s["customer_count"] for s in eligible)
    spend = sum(s["total_spend"] for s in eligible)
    # Shares are recalculated over sent segments only; otherwise the totals of a
    # withheld small segment could be worked out by subtraction.
    for s in eligible:
        s["share_of_customers"] = rounded(s["customer_count"] / customers * 100)
        s["share_of_spend"] = rounded(s["total_spend"] / spend * 100) if spend else 0.0
    return eligible


def build_messages(payload):
    data = json.dumps(payload, indent=2, ensure_ascii=False)
    return [{"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": PERSONA_PROMPT.replace("{segments_json}", data)}]


def call_groq(api_key, messages):
    """Return (text, error_message)."""
    try:
        response = Groq(api_key=api_key, timeout=60).chat.completions.create(
            model=MODEL,
            messages=messages,
            reasoning_effort=REASONING_EFFORT,
            max_completion_tokens=MAX_COMPLETION_TOKENS,
        )
        choice = response.choices[0]
        text = (choice.message.content or "").strip()
    except AuthenticationError:
        return None, "Groq rejected the API key. Check GROQ_API_KEY."
    except RateLimitError:
        return None, "Groq rate limit reached. Wait a minute and try again."
    except APIConnectionError:
        return None, "Could not connect to Groq (network problem or timeout)."
    except APIError as exc:
        return None, f"Groq API error: {exc}"
    except Exception as exc:
        return None, f"Unexpected error while calling Groq: {exc}"
    if choice.finish_reason == "length":
        return None, "The AI reply was cut off. Increase MAX_COMPLETION_TOKENS."
    if not text:
        return None, "Groq returned an empty response. Try again."
    return text, None


def strip_fences(text):
    text = text.strip()
    if text.startswith("```"):
        text = text[3:]
        if text.lower().startswith("json"):
            text = text[4:]
        text = text.strip().removesuffix("```")
    return text.strip()


def is_text(value):
    return isinstance(value, str) and bool(value.strip())


def find_urgency(sms):
    clean = " ".join(sms.lower().replace("’", "'").replace("-", " ").split())
    return [phrase for phrase in URGENCY_PHRASES if phrase in clean]


def check_item(item):
    """Return the reason for rejection, or None if the item passes."""
    if not (is_text(item.get("persona_name")) and is_text(item.get("persona"))):
        return "persona_name or persona is missing"
    offers = item.get("offers")
    if not (isinstance(offers, list) and len(offers) == 2 and all(map(is_text, offers))):
        return "it does not have exactly 2 offers"
    sms = item.get("sms")
    if not is_text(sms):
        return "the SMS is missing"
    if len(sms) > SMS_LIMIT:
        return f"the SMS has {len(sms)} characters (limit {SMS_LIMIT})"
    if find_urgency(sms):
        return f"the SMS uses false urgency: {', '.join(find_urgency(sms))}"
    return None


def parse_reply(text, sent_names):
    """Return (accepted items by segment, warnings, error_message)."""
    try:
        items = json.loads(strip_fences(text))
    except (json.JSONDecodeError, RecursionError):
        return {}, [], "The AI did not return valid JSON. Please try again."
    if not isinstance(items, list) or not items:
        return {}, [], "The AI reply was not a non-empty JSON list. Please try again."

    accepted, warnings, seen = {}, [], set()
    for number, item in enumerate(items, start=1):
        name = item.get("segment") if isinstance(item, dict) else None
        if not isinstance(name, str) or name not in sent_names:
            warnings.append(f"Rejected item {number}: unknown or missing segment name {name!r}.")
            continue
        if name in seen:
            warnings.append(f"Rejected item {number}: duplicate segment '{name}'.")
            continue
        seen.add(name)
        reason = check_item(item)
        if reason:
            warnings.append(f"Rejected '{name}': {reason}.")
        else:
            accepted[name] = item
    warnings += [f"The AI returned nothing for '{n}'." for n in sent_names if n not in seen]
    return accepted, warnings, None


# ---------- Display ----------
def money(value):
    return "n/a" if value is None else f"₹{value:,.0f}"


def number(value):
    return "n/a" if value is None else f"{value:,.1f}"


def show_card(stats, persona):
    with st.container(border=True):
        st.subheader(stats["segment"])
        count = stats["customer_count"]
        if count == 0:
            st.info("No customers in this segment.")
            return
        cols = st.columns(4)
        cols[0].metric("Customers", count, f"{stats['share_of_customers']}% of all",
                       delta_color="off", delta_arrow="off")
        cols[1].metric("Total spend", money(stats["total_spend"]),
                       f"{stats['share_of_spend']}% of all", delta_color="off", delta_arrow="off")
        cols[2].metric("Avg spend", money(stats["avg_spend"]))
        cols[3].metric("Avg orders", number(stats["avg_orders"]))
        mix = ", ".join(f"{k}: {v}%" for k, v in stats["city_tier_mix"].items())
        st.caption(f"Avg recency (days): {number(stats['avg_recency_days'])} | "
                   f"Top category: {stats['top_category']} | {mix}")

        if count < MIN_SEGMENT_SIZE:
            st.info(f"Fewer than {MIN_SEGMENT_SIZE} customers: not sent to the AI, "
                    "to protect individual privacy.")
        elif persona:
            # st.text shows AI output literally (no markdown or links)
            st.markdown("**Persona**")
            st.text(persona["persona_name"])
            st.text(persona["persona"])
            st.markdown("**Campaign offers**")
            for i, offer in enumerate(persona["offers"], start=1):
                st.text(f"{i}. {offer}")
            st.markdown("**Promotional SMS**")
            st.code(persona["sms"], language=None, wrap_lines=True)
            st.caption(f"{len(persona['sms'])} / {SMS_LIMIT} characters")
        else:
            st.caption("No persona yet.")


def personas_to_text(personas):
    blocks = []
    for name in SEGMENTS:
        if name in personas:
            p = personas[name]
            blocks.append(f"SEGMENT: {name}\nPERSONA: {p['persona_name']}\n{p['persona']}\n"
                          f"OFFER 1: {p['offers'][0]}\nOFFER 2: {p['offers'][1]}\n"
                          f"SMS ({len(p['sms'])} chars): {p['sms']}\n")
    return "AI-generated draft. Review before use.\n\n" + "\n".join(blocks)


# ---------- App ----------
def main():
    st.set_page_config(page_title="Persona Builder", layout="wide")
    st.title("Customer Segment Persona Builder")
    st.session_state.setdefault("prompt_log", [])
    st.session_state.setdefault("results", None)
    st.session_state.setdefault("data_signature", None)

    api_key = get_api_key()
    if not api_key:
        st.error("GROQ_API_KEY not found. Add it to .env or Streamlit Secrets. "
                 "Data and segments still work; AI generation is disabled.")

    uploaded = st.file_uploader("Upload customer transaction summary (CSV)", type="csv")
    use_sample = st.checkbox("Use sample data")
    if use_sample:
        if uploaded:
            st.info("Showing sample data. Untick the box to use your upload.")
        raw = read_csv(SAMPLE_PATH)
    elif uploaded:
        uploaded.seek(0)
        raw = read_csv(uploaded)
    else:
        st.session_state.results = None
        st.session_state.data_signature = None
        st.info("Upload a CSV or tick 'Use sample data'.")
        raw = None

    if raw is not None:
        signature = raw.to_csv(index=False)
        if signature != st.session_state.data_signature:  # input changed
            st.session_state.results = None
            st.session_state.data_signature = signature
        show_analysis(raw, api_key)

    log = st.session_state.prompt_log
    with st.expander(f"Prompt log ({len(log)} request(s))"):
        for i, entry in enumerate(log, start=1):
            st.markdown(f"**Request {i}** ({entry['time']})")
            for message in entry["messages"]:
                st.caption(message["role"])
                st.code(message["content"], language=None, wrap_lines=True)
        st.download_button("Download prompt log", json.dumps(log, indent=2, ensure_ascii=False),
                           "prompt_log.json", "application/json", disabled=not log)

    st.divider()
    st.caption("Segments come only from fixed pandas rules. AI writes text only and receives "
               "segment-level aggregates only. Review all AI output before use. "
               "Use synthetic data only.")


def show_analysis(raw, api_key):
    st.subheader("Data preview")
    st.dataframe(raw, hide_index=True)
    df = add_segments(clean_data(raw))
    summary = summarise(df)
    st.write(f"Valid customers used: **{len(df)}** of {len(raw)} rows")

    st.subheader("Segment rules (first match wins)")
    st.markdown(
        "1. orders_12m = 0 → **Lost**\n"
        "2. R ≥ 3, F ≥ 3 and M ≥ 3 → **Champions**\n"
        "3. R ≥ 3 and F ≥ 2 → **Loyal**\n"
        "4. R = 1, F ≤ 2 and M ≤ 2 → **Lost**\n"
        "5. Everyone else → **At Risk**")
    st.caption(f"Scores are 1 to 4. R (days, at most): {R_THRESHOLDS}. "
               f"F (orders, at least): {F_THRESHOLDS}. M (INR, at least): {M_THRESHOLDS}. "
               "Recency is counted back from the latest date in the file.")

    st.subheader("Segment summary")
    table = pd.DataFrame(summary)
    table["city_tier_mix"] = table["city_tier_mix"].apply(
        lambda mix: ", ".join(f"{k}: {v}%" for k, v in mix.items()))
    st.dataframe(table, hide_index=True)
    left, right = st.columns(2)
    left.markdown("**Segment size (customers)**")
    left.bar_chart(table, x="segment", y="customer_count")
    right.markdown("**Segment value (total spend, INR)**")
    right.bar_chart(table, x="segment", y="total_spend")

    st.subheader("Personas and campaigns")
    payload = build_payload(summary)
    if not payload:
        st.warning(f"No segment has at least {MIN_SEGMENT_SIZE} customers, "
                   "so nothing can be sent to the AI.")
    if st.button("Generate personas", type="primary", disabled=not (api_key and payload)):
        messages = build_messages(payload)
        st.session_state.prompt_log.append(
            {"time": f"{pd.Timestamp.now():%Y-%m-%d %H:%M:%S}", "messages": messages})
        st.session_state.results = None
        with st.spinner("Writing personas..."):
            text, error = call_groq(api_key, messages)
        if not error:
            personas, warnings, error = parse_reply(text, [s["segment"] for s in payload])
        if error:
            st.error(error)
        else:
            st.session_state.results = {"personas": personas, "warnings": warnings}

    results = st.session_state.results or {"personas": {}, "warnings": []}
    for warning in results["warnings"]:
        st.warning(warning)
    for stats in summary:
        show_card(stats, results["personas"].get(stats["segment"]))
    if results["personas"]:
        st.download_button("Download personas, offers and SMS",
                           personas_to_text(results["personas"]), "personas.txt", "text/plain")


if __name__ == "__main__":
    main()
