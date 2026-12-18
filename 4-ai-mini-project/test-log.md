# Test Log

Fill in **Actual** and **Pass/Fail** after running. Test 1-5: normal. 6-8: edge. 9-10: invalid. 11-12: extra.

| Test # | Input | Expected | Actual | Pass/Fail | Notes |
|---|---|---|---|---|---|
| 1 | Tick "Use sample data" | Preview shows 260 rows; info that 7 rows have no purchase date | | | Normal |
| 2 | Sample data, segment table | Champions 58, Loyal 82, At Risk 65, Lost 55 (total 260) | | | Normal |
| 3 | Sample data, charts | One bar chart of customer count and one of total spend, matching the table | | | Normal |
| 4 | Sample data, click "Generate personas" | Up to 4 cards, each with persona, 2 offers, SMS of 160 characters or fewer; any rejected item shows a warning | | | Normal. Needs API key |
| 5 | After test 4, open prompt log and download both files | Log has segment aggregates only (no "CUST"); TXT has the accepted personas | | | Normal |
| 6 | Upload data/small_segment.csv and generate | Champions has 2 customers, shows numbers and privacy note; Champions is absent from the prompt log | | | Edge: very small segment |
| 7 | data/small_segment.csv, rows CUST9016 and CUST9017 (0 orders) | Both counted in Lost (Lost = 5); no crash | | | Edge: zero orders |
| 8 | data/small_segment.csv, row CUST9012 (date 31/11/2026) | Warning: 1 unparseable date; row kept with R = 1, in At Risk | | | Edge: unparseable date |
| 9 | Upload an empty file named empty.csv | Error "The file is empty."; app stops | | | Invalid |
| 10 | Upload a CSV with only columns name,amount | Error listing the missing columns; app stops | | | Invalid |
| 11 | Remove GROQ_API_KEY and restart | Data, segments and charts shown; error message; AI button disabled | | | Missing key |
| 12 | Add a row with orders_12m = -1 and copy an existing row | Two warnings (negative value, duplicate ID); both rows excluded | | | Bad rows |
