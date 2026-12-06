# Idea-to-Revenue flowchart

**Label:** Notes (interactive method diagram)

## What it is

A single self-contained HTML page that maps how an idea moves to revenue: 12 stages and 7 yes/no decision gates. Click any stage to open its purpose, key activities, required inputs, deliverables, suggested owner role, a completion checklist and the next step. Checklist progress saves in the browser. It has desktop, mobile and print layouts.

This is a planning method, not a product. Owner roles are generic (Product Owner, Tech Lead and so on).

## How to run

Open `index.html` in any modern browser. No build step and no server needed.

Optional test (checks structure, panels, keyboard focus, checklists and print):

```bash
pip install playwright
playwright install chromium
python tests/test_flowchart.py
```

Set `CHROME_PATH` to use an installed Chrome instead of the Playwright browser.

## Screenshots

Screenshots coming soon.

---

Built by 48PEGASUS · [jgbrowning.com](https://jgbrowning.com)
