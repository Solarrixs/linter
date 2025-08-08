# Comprehensive Test File for Contrary Research Linter
# This file contains intentional violations and correct examples to test all linting rules

## Rule 1: Dash Spacing - En/em dashes must have spaces around them

### Violations (should be flagged):
- This is wrong–no spaces around dash
- Wrong spacing –before only
- Wrong spacing– after only  
- Multiple–issues–in–one–line

### Correct examples (should NOT be flagged):
- This is correct – proper spacing around dash
- Another example — with em dash properly spaced
- Multiple — examples — in — one — line

### Edge cases:
- Phone number 555-1234 (should not be flagged)
- Date range 2020-2025 (should not be flagged)

---

## Rule 2: Quotation Period Placement - Periods should go inside quotation marks

### Violations (should be flagged):
- He said "this is wrong".
- The report mentioned "key findings".
- Multiple "violations" and "problems".

### Correct examples (should NOT be flagged):
- He said "this is correct."
- The report mentioned "key findings."
- Multiple "correct examples" and "proper usage."

### Edge cases:
- Code examples with "quotes" in technical contexts
- Questions like "Is this right?"

---

## Rule 3: Relative Time Words - Avoid relative time words

### Violations (should be flagged):
- The company was founded recently.
- They raised funding last year.
- Currently, the market is growing.
- The product launched this month.

### Correct examples (should NOT be flagged):
- The company was founded in 2023.
- They raised funding in December 2024.
- As of January 2025, the market is growing.
- The product launched in March 2024.

### Edge cases:
- "Currently" in technical documentation might be acceptable
- Historical context: "recently discovered" for scientific findings

---

## Rule 4: Number Formatting - Numbers 1-9 should be spelled out

### Violations (should be flagged):
- The company has 5 employees.
- They raised 3 rounds of funding.
- There are 9 board members.
- The 7 key features include advanced analytics.

### Correct examples (should NOT be flagged):
- The company has five employees.
- They raised three rounds of funding.
- There are nine board members.
- The seven key features include advanced analytics.
- The company raised $10 million (double digits okay)
- Founded in 1995 (years okay)
- They own 15% of the market (percentages with double digits okay)
- Located at 123 Main Street (addresses okay)
- 3rd quarter results (ordinals okay)
- Temperature of 5°F (degrees okay)
- $5 purchase (currency okay as will be caught by currency rule)

### Edge cases:
- Version 2.5 of the software (decimals should not be flagged)
- 5:00 p.m. meeting time (time should not be flagged but will be caught by time rule)
- Range of 3-5 years (ranges should not be flagged)

---

## Rule 5: Google Highlight URLs - Remove #:~: from URLs

### Violations (should be flagged):
- [Example link](https://example.com/page#:~:text=highlight)
- [Another example](https://docs.google.com/document#:~:text=some%20text)

### Correct examples (should NOT be flagged):
- [Clean link](https://example.com/page)
- [Proper URL](https://docs.google.com/document)

### Edge cases:
- [Link with fragment](https://example.com/page#section) (fragments without highlights okay)

---

## Rule 6: Hyperlink Length - Links should be 1-3 words except after "Source:"

### Violations (should be flagged):
- [This is a very long hyperlink text that exceeds the limit](https://example.com)
- [Another example of overly long link text](https://example.com)

### Correct examples (should NOT be flagged):
- [Short link](https://example.com)
- [Two words](https://example.com)
- [Three word link](https://example.com)
- Source: [This can be a longer source link with multiple words](https://example.com)

### Edge cases:
- Source: [Even very long source links are acceptable for attribution purposes](https://example.com)

---

## Rule 7: Banned Words and Phrases - Avoid marketing/subjective language

### Violations (should be flagged):
- This revolutionary platform is seamless.
- Our exponential growth leverages synergy.
- The company boasts innovative solutions.
- We ultimately facilitate robust optimization.
- The startup has been growing rapidly.
- The product has shown great promise.
- That included several key features.
- The team as well as the investors are excited.

### Correct examples (should NOT be flagged):
- This platform provides specific functionality.
- The company achieved 40% growth in 2024.
- The startup offers three core services.
- The product includes advanced analytics.
- The team and investors support the vision.

### Edge cases:
- "Revolutionary War" (historical context should not be flagged)
- Technical terms in proper context

---

## Rule 8: Oxford Comma - Enforce Oxford comma usage

### Violations (should be flagged):
- The company sells software, hardware and services.
- They hired engineers, designers and product managers.
- The features include analytics, reporting and dashboards.

### Correct examples (should NOT be flagged):
- The company sells software, hardware, and services.
- They hired engineers, designers, and product managers.
- The features include analytics, reporting, and dashboards.

### Edge cases:
- Two-item lists: "software and hardware" (should not be flagged)

---

## Rule 9: Co-founder Hyphenation - Use "co-founder" not "cofounder"

### Violations (should be flagged):
- The cofounder started the company.
- She cofounded the startup in 2020.
- They are cofounding a new venture.

### Correct examples (should NOT be flagged):
- The co-founder started the company.
- She co-founded the startup in 2020.
- They are co-founding a new venture.

### Edge cases:
- "Founder" without "co" prefix (should not be flagged)

---

## Rule 10: Style Corrections - Various style standardizations

### Early Stage Violations (should be flagged):
- The company is in early stage development.
- This early stage startup shows promise.

### Early Stage Correct (should NOT be flagged):
- The company is in early-stage development.
- This early-stage startup shows promise.

### Series Capitalization Violations (should be flagged):
- They raised a series a round.
- The series b funding was successful.
- Planning for series c next year.

### Series Capitalization Correct (should NOT be flagged):
- They raised a Series A round.
- The Series B funding was successful.
- Planning for Series C next year.

### US Abbreviation Violations (should be flagged):
- The U.S. market is large.
- Based in the U.S. since 2020.

### US Abbreviation Correct (should NOT be flagged):
- The US market is large.
- Based in the US since 2020.

### COVID Reference Violations (should be flagged):
- COVID impacted the business.
- During the pandemic, sales dropped.

### COVID Reference Correct (should NOT be flagged):
- COVID-19 impacted the business.
- During COVID-19, sales dropped.

### Ecommerce Violations (should be flagged):
- This eCommerce platform is growing.
- The e-commerce solution is robust.
- E-Commerce sales increased.

### Ecommerce Correct (should NOT be flagged):
- This ecommerce platform is growing.
- The ecommerce solution is effective.

### Lidar Violations (should be flagged):
- They use LiDAR technology.
- The LIDAR system is advanced.

### Lidar Correct (should NOT be flagged):
- They use lidar technology.
- The lidar system is advanced.

### Startup Violations (should be flagged):
- This start-up is promising.
- The start up scene is vibrant.

### Startup Correct (should NOT be flagged):
- This startup is promising.
- The startup scene is vibrant.

---

## Rule 11: Time Format - Use lowercase a.m./p.m. with periods

### Violations (should be flagged):
- The meeting is at 3:00 PM.
- Conference starts at 9:30 AM.
- Deadline is 5:45 PM today.

### Correct examples (should NOT be flagged):
- The meeting is at 3:00 p.m.
- Conference starts at 9:30 a.m.
- Deadline is 5:45 p.m. today.

### Edge cases:
- 24-hour format: 15:30 (should not be flagged)
- Time without AM/PM: 3:00 (should not be flagged)

---

## Rule 12: Possessive S - Add 's to singular nouns ending in s

### Violations (should be flagged):
- This is Harris' company.
- Chainalysis' technology is advanced.
- The business' growth is strong.

### Correct examples (should NOT be flagged):
- This is Harris's company.
- Chainalysis's technology is advanced.
- The business's growth is strong.

### Edge cases:
- Plural possessives: "companies' revenues" (should not be flagged)
- Names not ending in s: "John's company" (should not be flagged)

---

## Rule 13: Decades Apostrophe - No apostrophes before s in decades

### Violations (should be flagged):
- The 1990's were great years.
- Music from the '80's is popular.
- The early 2000's saw rapid growth.

### Correct examples (should NOT be flagged):
- The 1990s were great years.
- Music from the '80s is popular.
- The early 2000s saw rapid growth.
- The 1990s' impact was significant. (possessive is correct)

### Edge cases:
- Specific year possessive: "1990's impact" (should not be flagged as it's possessive of specific year)

---

## Rule 14: Currency Ranges - Spell out 1-9 and repeat currency symbol

### Violations (should be flagged):
- Valuation of $5 million - $10 million.
- Investment range: $2 billion to $8 billion.
- Funding between $1 million - $15 million.

### Correct examples (should NOT be flagged):
- Valuation of $five million - $10 million.
- Investment range: $two billion - $eight billion.
- Funding between $one million - $15 million.
- Large range: $15 million - $50 million. (double digits okay)

### Edge cases:
- Non-currency ranges: 5-10 employees (should not be flagged)
- Single amounts: $5 million (will be caught by number rule)

---

## Rule 15: Parenthetical Period Placement - Periods after parentheses

### Violations (should be flagged):
- This is wrong (don't do it like this.)
- Another example (with period inside.)
- Multiple cases (all wrong.) throughout the text.

### Correct examples (should NOT be flagged):
- This is correct (for example, like this).
- Another example (with period outside).
- Multiple cases (all correct) throughout the text.

### Edge cases:
- Parentheses mid-sentence (like this) should not trigger the rule.
- Complete sentences in parentheses. (These are okay as standalone.)

---

## Additional Test Cases for Edge Cases

### URL Exclusions - Banned words in URLs should not be flagged:
- Visit [our website](https://example.com/our-revolutionary-platform) for more info.
- The [ultimate guide](https://example.com/ultimate-optimization-guide) is helpful.

### Code Blocks - Should be ignored:
```
This code block contains violations:
- The 5 main functions
- Uses revolutionary algorithm  
- series a funding data
```

### Mixed Violations - Multiple rules in one line:
- The 3 cofounders raised series a funding last year at 2:00 PM (approximately $5 million - $10 million.)

### Possessive Edge Cases:
- The companies' joint venture (plural possessive - should not be flagged)
- James' book vs James's book (current rule should flag James')

### Number Context Exclusions:
- Founded in May 5, 2020 (dates should not be flagged)
- Page 5 of the document (page numbers should not be flagged)
- 5% market share (percentages should not be flagged)
- $5 million revenue (currency should not be flagged for digits but may be flagged by currency range rule)

---

## Summary
This test file contains approximately:
- 50+ intentional violations across all 15 rules
- 50+ correct examples that should not be flagged
- 20+ edge cases to test rule boundaries
- Mixed scenarios to test multiple rules interaction