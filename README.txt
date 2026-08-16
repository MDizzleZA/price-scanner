Price Scanner
====================

WHAT IT DOES
Searches South African IT retailers for a product code / model / keyword and
shows every store's current price, stock status, deal notes and product link.

HOW TO RUN
1. Copy this whole folder anywhere on your PC (Desktop is fine).
2. Double-click PriceScanner.exe
   - If Windows SmartScreen appears: click "More info" then "Run anyway".
3. Type a product code or model (e.g. "RTX 4060" or "MX Anywhere 3S"),
   tick the stores you want, and press Search (or Enter).

TIPS
- "All stores (toggle)" ticks/unticks every store at once.
- Double-click any result row to open the product page in your browser
  (the full link is also shown in the Product URL column).
- "Clear results" empties the table for a fresh start.
- You can paste a full spec line (e.g. "Asus Zenbook UX3405 Intel Core Ultra
  9 32GB RAM 1TB SSD") - if a store finds nothing, the app automatically
  retries with the short form ("Asus Zenbook UX3405") and marks those rows.
- Click a column heading to sort (click again to reverse).
- "Export to Excel" / "Export CSV" saves the current results.
- Every search is also auto-logged to history\searches.csv next to the app,
  so you can compare prices over time in Excel.
- Your store selection is remembered between runs.

STORES
Live prices: Wootware, Takealot, Makro, Incredible Connection, First Shop,
Computer Mania, Matrix Warehouse, PC International, PC Shopper, GeeWiz, Loot,
HiFi Corp, Esquire, Scoop, Miro, Linkqage, CH Africa.

Link-only (these stores block automated price reads - the row gives you a
one-click link that opens their search in your browser):
Evetech, Dreamware Tech, Game, Amazon South Africa.

Rebel Tech closed down in 2026 and was removed.

NOTES
- Prices are what each store publishes at the moment you search (incl. VAT
  where the store shows it that way). Always confirm on the product page
  before quoting a customer.
- Some results may show related models when a store has no exact match -
  that is the store's own search behaviour.
- Needs an internet connection. Nothing is installed; delete the folder to
  remove the app completely.

MAINTENANCE
- Stores are defined
  in stores.json; a copy of stores.json placed next to PriceScanner.exe
  overrides the built-in list without rebuilding.
- If one store stops returning results after a website redesign, run
  "python test_stores.py <query> <store_id>" in the source folder to debug.
