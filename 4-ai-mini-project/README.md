# Customer Segment Persona Builder

Upload customer transaction summaries and get RFM segments, personas, campaign offers and SMS drafts.

## Problem and Dataset Source
Marketers need to turn transaction summaries into campaigns without exposing individual customers.
The data is **synthetic**, created by `generate_data.py` with a fixed random seed (260 rows). No real customer data is used.

Columns: `customer_id, city_tier, last_purchase_date, orders_12m, spend_12m, top_category`.

Run locally: `pip install -r requirements.txt`, copy `.env.example` to `.env`, add your key, then `streamlit run app.py`.

## AI Workflow and Prompts
1. pandas validates the data, scores RFM and assigns segments.
2. pandas computes segment aggregates. Segments under 5 customers are removed.
3. One request goes to Groq with the remaining aggregates.
4. Python checks the JSON: segment names, 2 offers, SMS length and urgency phrases.
5. A person reviews the text before use.

Shares sent to the AI are calculated over the sent segments only, so a withheld segment's totals cannot be worked out by subtraction.

All prompts are in [prompts/prompts.md](prompts/prompts.md).

Example prompt as built by the app from the sample data (aggregates only):

**system**
```text
You are a careful marketing copywriter for an Indian retail business.
You write text only. You never score customers, assign segments or calculate statistics.
Rules:
- No stereotypes or assumptions about gender, religion, region, age, caste or income class.
- City tier is a location category, not a personality trait.
- No false urgency or pressure tactics.
- Do not invent statistics, facts, prices or customer details. Use only the data given.
- Reply with raw JSON only: no markdown, no code fences, no commentary.
```
**user**
```text
Below are aggregate statistics for customer segments. Spend is in INR.
For EACH segment in the data, write one object in a JSON list with exactly these keys:
"segment": the segment name, copied exactly from the data
"persona_name": a short neutral name based on buying behaviour
"persona": 2 to 3 sentences describing buying behaviour
"offers": a list of exactly 2 campaign offer strings
"sms": one promotional SMS of at most 160 characters, including spaces
Return only the JSON list.

SEGMENT DATA:
[
  {
    "segment": "Champions",
    "customer_count": 58,
    "share_of_customers": 22.3,
    "total_spend": 4551493.0,
    "share_of_spend": 57.7,
    "avg_spend": 78474.0,
    "avg_orders": 15.5,
    "avg_recency_days": 39.9,
    "top_category": "Fashion",
    "city_tier_mix": {
      "Tier 1": 51.7,
      "Tier 2": 13.8,
      "Tier 3": 34.5
    }
  },
  {
    "segment": "Loyal",
    "customer_count": 82,
    "share_of_customers": 31.5,
    "total_spend": 726662.0,
    "share_of_spend": 9.2,
    "avg_spend": 8861.7,
    "avg_orders": 6.2,
    "avg_recency_days": 45.2,
    "top_category": "Electronics",
    "city_tier_mix": {
      "Tier 1": 35.4,
      "Tier 2": 35.4,
      "Tier 3": 29.3
    }
  },
  {
    "segment": "At Risk",
    "customer_count": 65,
    "share_of_customers": 25.0,
    "total_spend": 2513663.0,
    "share_of_spend": 31.9,
    "avg_spend": 38671.7,
    "avg_orders": 12.4,
    "avg_recency_days": 198.0,
    "top_category": "Fashion",
    "city_tier_mix": {
      "Tier 1": 32.3,
      "Tier 2": 40.0,
      "Tier 3": 27.7
    }
  },
  {
    "segment": "Lost",
    "customer_count": 55,
    "share_of_customers": 21.2,
    "total_spend": 91300.0,
    "share_of_spend": 1.2,
    "avg_spend": 1660.0,
    "avg_orders": 2.3,
    "avg_recency_days": 356.4,
    "top_category": "Books",
    "city_tier_mix": {
      "Tier 1": 20.0,
      "Tier 2": 38.2,
      "Tier 3": 41.8
    }
  }
]
```

## Model Used
`openai/gpt-oss-20b` via the Groq API, with `reasoning_effort="low"` and `max_completion_tokens=4000`.

## Test Results
See [test-log.md](test-log.md).

Summary (fill in after testing): ___ of 12 tests passed.

## Improvement and Re-test
Change: PERSONA_PROMPT version 2 (SMS target of 140 characters). See `prompts/prompts.md`.

Result before (version 1):

Result after (version 2):

## Responsible AI Checks
Enforced in code:
- AI never scores or segments; it receives aggregates only.
- Segments under 5 customers are not sent.
- Invented or duplicate segments, wrong offer counts, long SMS and listed urgency phrases are rejected.

Manual review before use (tick after checking):
- [ ] No stereotypes about gender, religion, region, age, caste or income class
- [ ] No invented statistics, prices or discounts that the business has not approved
- [ ] No pressure or false urgency in offers, persona or SMS
- [ ] Marketing consent and SMS regulations confirmed before sending anything

Limitation: the urgency check covers only the SMS and only the listed English phrases.

## Live App Link

