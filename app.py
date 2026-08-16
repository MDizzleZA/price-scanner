"""Price Scanner - searches online retailers for a product code.

Run directly (python app.py) or as the packaged PriceScanner.exe.
"""
from __future__ import annotations

import queue
import threading
import tkinter as tk
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from tkinter import BooleanVar, END, StringVar, Tk, filedialog, messagebox, ttk

from core import export, history, http, settings
from core.models import (ERROR, LINK_ONLY, LOGIN_REQUIRED, NO_MATCH, OK,
                         ProductResult)
from core.query import (candidates, is_sku_like, relevance_tokens, sanitize,
                        simplify)
from core.registry import load_stores

APP_TITLE = 'Price Scanner'
MAX_WORKERS = 8

STATUS_LABELS = {
    NO_MATCH: 'No match',
    ERROR: 'Failed',
    LINK_ONLY: 'Open in browser',
    LOGIN_REQUIRED: 'Login required',
}

# palette - monochrome with one restrained action colour
BG = '#f3f4f6'
PANEL = '#ffffff'
HEADER_BG = '#1e242e'
HEADER_FG = '#ffffff'
HEADER_SUB = '#98a2b3'
ACCENT = '#2f6fb3'
ACCENT_DARK = '#255a92'
STRIPE = '#eef1f5'
ERR_FG = '#b3261e'
INFO_FG = '#5f6b7a'
FONT = ('Segoe UI', 10)
FONT_BOLD = ('Segoe UI Semibold', 10)


def _search_link_row(store: dict, query: str, kind: str,
                     note: str = '') -> ProductResult | None:
    """Build a clickable 'open search on site' row for stores whose config
    has a search_url. Used when the store returned no match or blocked us -
    staff can then verify manually with one click."""
    from engines.base import build_url
    cfg = store.get('config', {})
    if not (cfg.get('base_url') and cfg.get('search_url')):
        return None
    simple = simplify(query)
    labels = {
        'no_match': f'No local match - open search for "{simple}" on site',
        'blocked': f'Store blocked this lookup - open search for "{simple}" on site',
    }
    details = {
        'no_match': 'Nothing matched here - click to check on the store',
        'blocked': 'Search failed - use the link instead',
    }
    return ProductResult(
        store=store['name'],
        title=labels.get(kind, labels['no_match']),
        url=build_url(cfg['search_url'], cfg['base_url'], simple),
        status=LINK_ONLY,
        note=note,
        details=details.get(kind, details['no_match']),
    )


def _error_fallback(store: dict, query: str, exc: Exception) -> ProductResult:
    """A failed store degrades to a clickable open-in-browser row when its
    config has a search_url; otherwise a plain error row."""
    note = f'{type(exc).__name__}: {exc}'
    row = _search_link_row(store, query, 'blocked', note=note)
    if row is not None:
        return row
    return ProductResult(store=store['name'], status=ERROR, note=note)


def _is_relevant(result: ProductResult, tokens: list[str], sku_query: bool) -> bool:
    """Filter out store search "popular items" fallbacks that don't actually
    contain the query. Checks the product title and the URL PATH only -
    stores like Makro/Takealot echo the search term back into the URL query
    string (`?q=<query>`), which would otherwise make every row match."""
    if not tokens:
        return True
    url_path = (result.url or '').split('?', 1)[0].split('#', 1)[0]
    haystack = f'{result.title or ""} {url_path}'.lower()
    return any(tok in haystack for tok in tokens)


def run_store_search(store: dict, query: str) -> list[ProductResult]:
    """Search one store, walking the candidate query forms (as typed ->
    simplified -> SKU dash-variants) until something plausibly matches. OK
    rows whose title/URL doesn't contain the query are dropped so the loop
    can try the next candidate instead of stopping on store-side noise."""
    session = http.make_session(
        impersonate=bool(store.get('config', {}).get('impersonate')))
    sanitised = sanitize(query)
    sku_query = is_sku_like(sanitised)
    # Relevance tokens are always derived from the ORIGINAL query, not the
    # current candidate, so a spaced-SKU probe like "910 006929" doesn't get
    # tokenised into loose ["910", "006929"] tokens that would match noise.
    base_tokens = relevance_tokens(sanitised)
    try:
        for candidate in candidates(query):
            attempt = store['search_fn'](session, candidate, store)
            # error / link-only rows: retrying won't help - return as-is
            if any(r.status not in (OK, NO_MATCH) for r in attempt):
                return attempt
            tokens = base_tokens
            ok_rows = [r for r in attempt if r.status == OK]
            relevant_ok = [r for r in ok_rows if _is_relevant(r, tokens, sku_query)]
            # If any row plausibly contains the query, keep only those rows.
            # If none do, some SKU searches (e.g. PC Shopper) still return
            # the right product because they index SKUs internally without
            # putting them in the title/URL - so trust a single-row response
            # for SKU queries; reject 2+ irrelevant rows as store noise.
            if relevant_ok:
                filtered = [r for r in attempt if r.status != OK] + relevant_ok
            elif sku_query and len(ok_rows) == 1:
                filtered = attempt  # targeted single-hit, trust the store
            else:
                filtered = [r for r in attempt if r.status != OK]
            has_ok = any(r.status == OK for r in filtered)
            if has_ok:
                if candidate.lower() != sanitised.lower():
                    for r in filtered:
                        if r.status == OK and not r.details:
                            r.details = f'matched "{candidate}"'
                return filtered
        # Nothing matched across all candidates. If the store's config has a
        # search_url, return a clickable "search on site" row so the staff
        # member can verify manually instead of just seeing "No match".
        link = _search_link_row(store, query, 'no_match')
        if link is not None:
            return [link]
        return [ProductResult(store=store['name'], status=NO_MATCH)]
    except Exception as exc:  # noqa: BLE001 - any store failure becomes a row
        return [_error_fallback(store, query, exc)]
    finally:
        session.close()


class PriceScannerApp:
    def __init__(self, root: Tk) -> None:
        self.root = root
        root.title(APP_TITLE)
        root.geometry('1380x720')
        root.minsize(1000, 540)
        root.configure(background=BG)

        self.stores = load_stores()
        self.saved = settings.load()
        self.store_vars: dict[str, BooleanVar] = {}
        self.results: list[ProductResult] = []
        self.result_queue: queue.Queue = queue.Queue()
        self.search_generation = 0
        self.stop_event = threading.Event()
        self.executor: ThreadPoolExecutor | None = None
        self.stores_done = 0
        self.stores_total = 0
        self.current_query = ''
        self.sort_reverse: dict[str, bool] = {}
        self._item_urls: dict[str, str] = {}
        self._item_status: dict[str, str] = {}
        self._item_prices: dict[str, float] = {}

        self._build_style()
        self._build_ui()
        root.protocol('WM_DELETE_WINDOW', self._on_close)
        self._poll_queue()

    # ---------------------------------------------------------------- style

    def _build_style(self) -> None:
        style = ttk.Style(self.root)
        style.theme_use('clam')
        style.configure('.', font=FONT, background=BG, foreground='#1d2129')
        style.configure('TFrame', background=BG)
        style.configure('TLabel', background=BG)
        style.configure('Header.TFrame', background=HEADER_BG)
        style.configure('HeaderTitle.TLabel', background=HEADER_BG,
                        foreground=HEADER_FG, font=('Segoe UI Semibold', 15))
        style.configure('HeaderSub.TLabel', background=HEADER_BG,
                        foreground=HEADER_SUB, font=('Segoe UI', 9))
        style.configure('Accent.TButton', background=ACCENT, foreground='white',
                        font=FONT_BOLD, padding=(16, 6), borderwidth=0,
                        focusthickness=0)
        style.map('Accent.TButton',
                  background=[('disabled', '#a8c1da'), ('active', ACCENT_DARK)])
        style.configure('TButton', padding=(12, 5), background='#e4e7ec',
                        borderwidth=0)
        style.map('TButton', background=[('active', '#d4d9e0')])
        style.configure('Treeview', rowheight=26, background=PANEL,
                        fieldbackground=PANEL, borderwidth=0)
        style.configure('Treeview.Heading', font=FONT_BOLD,
                        background='#e4e7ec', relief='flat', padding=(6, 5))
        style.map('Treeview.Heading', background=[('active', '#d4d9e0')])
        style.configure('TLabelframe', background=BG, borderwidth=1,
                        relief='solid', bordercolor='#d8dce2')
        style.configure('TLabelframe.Label', background=BG, font=FONT_BOLD)
        style.configure('TCheckbutton', background=BG)
        style.map('TCheckbutton', background=[('active', BG)])
        style.configure('Status.TLabel', background=PANEL, foreground=INFO_FG,
                        padding=(10, 6))
        style.configure('TEntry', padding=4)

    # ------------------------------------------------------------------ UI

    def _build_ui(self) -> None:
        # header bar
        header = ttk.Frame(self.root, style='Header.TFrame', padding=(16, 10))
        header.pack(fill='x')
        left_h = ttk.Frame(header, style='Header.TFrame')
        left_h.pack(side='left')
        ttk.Label(left_h, text='Price Scanner',
                  style='HeaderTitle.TLabel').pack(anchor='w')
        ttk.Label(left_h, text='Live price check across South African IT stores',
                  style='HeaderSub.TLabel').pack(anchor='w')

        # search row
        top = ttk.Frame(self.root, padding=(12, 12, 12, 6))
        top.pack(fill='x')
        ttk.Label(top, text='Product / SKU / model number:', font=FONT_BOLD
                  ).pack(side='left')
        self.query_var = StringVar()
        entry = ttk.Entry(top, textvariable=self.query_var, width=48,
                          font=('Segoe UI', 11))
        entry.pack(side='left', padx=10, ipady=2)
        entry.bind('<Return>', lambda e: self.start_search())
        entry.focus_set()
        self.search_btn = ttk.Button(top, text='Search', style='Accent.TButton',
                                     command=self.start_search)
        self.search_btn.pack(side='left')
        self.stop_btn = ttk.Button(top, text='Stop', command=self.stop_search,
                                   state='disabled')
        self.stop_btn.pack(side='left', padx=(8, 0))
        ttk.Button(top, text='Clear results', command=self.clear_results
                   ).pack(side='left', padx=(8, 0))

        body = ttk.Frame(self.root, padding=(12, 4, 12, 0))
        body.pack(fill='both', expand=True)

        # --- store checkbox panel (left, scrollable)
        left = ttk.LabelFrame(body, text=' Stores ', padding=8)
        left.pack(side='left', fill='y', padx=(0, 10))

        self.all_var = BooleanVar(value=True)
        ttk.Checkbutton(left, text='All stores (toggle)', variable=self.all_var,
                        command=self._toggle_all).pack(anchor='w', pady=(0, 4))
        ttk.Separator(left).pack(fill='x', pady=3)

        canvas = tk.Canvas(left, width=215, highlightthickness=0, bg=BG)
        scroll = ttk.Scrollbar(left, orient='vertical', command=canvas.yview)
        inner = ttk.Frame(canvas)
        inner.bind('<Configure>',
                   lambda e: canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.create_window((0, 0), window=inner, anchor='nw')
        canvas.configure(yscrollcommand=scroll.set)
        canvas.pack(side='left', fill='both', expand=True)
        scroll.pack(side='right', fill='y')
        canvas.bind_all('<MouseWheel>', lambda e: canvas.yview_scroll(
            -1 * (e.delta // 120), 'units') if canvas.winfo_exists() else None)

        selected_ids = set(self.saved.get('selected_stores', []))
        current_cat = None
        for store in self.stores:
            if store.get('category') != current_cat:
                current_cat = store.get('category')
                ttk.Label(inner, text=current_cat, font=FONT_BOLD,
                          foreground=INFO_FG).pack(anchor='w', pady=(8, 1))
            checked = store['id'] in selected_ids if selected_ids else True
            var = BooleanVar(value=checked)
            self.store_vars[store['id']] = var
            ttk.Checkbutton(inner, text=store['name'], variable=var,
                            command=self._sync_all_toggle).pack(anchor='w', padx=8)
        self._sync_all_toggle()

        # --- results table
        right = ttk.Frame(body)
        right.pack(side='left', fill='both', expand=True)
        columns = ('store', 'product', 'price', 'availability', 'details',
                   'status', 'url')
        headings = ('Store', 'Product', 'Price', 'Availability',
                    'Details / Deal', 'Status', 'Product URL')
        widths = (125, 330, 90, 95, 170, 105, 230)
        self.tree = ttk.Treeview(right, columns=columns, show='headings',
                                 selectmode='browse')
        for col, head, width in zip(columns, headings, widths):
            self.tree.heading(col, text=head,
                              command=lambda c=col: self._sort_by(c))
            self.tree.column(col, width=width,
                             anchor='e' if col == 'price' else 'w')
        vsb = ttk.Scrollbar(right, orient='vertical', command=self.tree.yview)
        hsb = ttk.Scrollbar(right, orient='horizontal', command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.tree.grid(row=0, column=0, sticky='nsew')
        vsb.grid(row=0, column=1, sticky='ns')
        hsb.grid(row=1, column=0, sticky='ew')
        right.rowconfigure(0, weight=1)
        right.columnconfigure(0, weight=1)
        self.tree.bind('<Double-1>', self._open_selected)
        self.tree.bind('<ButtonRelease-1>', self._on_click)
        self.tree.bind('<Motion>', self._on_hover)
        self.tree.tag_configure('error', foreground=ERR_FG)
        self.tree.tag_configure('info', foreground=INFO_FG)
        self.tree.tag_configure('even', background=STRIPE)
        self.tree.tag_configure('url', foreground=ACCENT)
        self.tree.tag_configure('best', background='#e6f4ea',
                                foreground='#1e6b30', font=FONT_BOLD)

        # --- bottom bar
        bottom = ttk.Frame(self.root, padding=12)
        bottom.pack(fill='x')
        self.status_var = StringVar(value='Ready. Tick stores, enter a product '
                                          'name, SKU or model number and press Search.')
        ttk.Label(bottom, textvariable=self.status_var).pack(side='left')
        self.progress = ttk.Progressbar(bottom, mode='determinate', length=180)
        self.progress.pack(side='left', padx=12)
        ttk.Button(bottom, text='Export CSV',
                   command=lambda: self._export('csv')).pack(side='right')
        ttk.Button(bottom, text='Export to Excel',
                   command=lambda: self._export('xlsx')).pack(side='right', padx=8)
        ttk.Label(bottom, text='Single-click a URL, or double-click a row.',
                  foreground=INFO_FG).pack(side='right', padx=12)

    # ------------------------------------------------------- store toggles

    def _toggle_all(self) -> None:
        value = self.all_var.get()
        for var in self.store_vars.values():
            var.set(value)

    def _sync_all_toggle(self) -> None:
        self.all_var.set(all(v.get() for v in self.store_vars.values()))

    def _selected_stores(self) -> list[dict]:
        return [s for s in self.stores if self.store_vars[s['id']].get()]

    # ------------------------------------------------------------- search

    def start_search(self) -> None:
        query = sanitize(self.query_var.get())
        if not query:
            messagebox.showinfo(APP_TITLE, 'Enter a product code or model to search.')
            return
        stores = self._selected_stores()
        if not stores:
            messagebox.showinfo(APP_TITLE, 'Tick at least one store to search.')
            return

        settings.save({'selected_stores': [s['id'] for s in stores]})
        self.clear_results(keep_status=True)  # also stops any running search
        self.search_generation += 1
        generation = self.search_generation
        self.stop_event = threading.Event()
        self.current_query = query
        self.stores_done = 0
        self.stores_total = len(stores)
        self.search_btn.config(state='disabled')
        self.stop_btn.config(state='normal')
        self.progress.config(maximum=self.stores_total, value=0)
        self.status_var.set(f'Searching {len(stores)} stores for "{query}"...')

        self.executor = ThreadPoolExecutor(max_workers=MAX_WORKERS)
        stop_event = self.stop_event
        for store in stores:
            self.executor.submit(self._search_store, store, query, generation,
                                 stop_event)
        self.executor.shutdown(wait=False)

    def _search_store(self, store: dict, query: str, generation: int,
                      stop_event: threading.Event) -> None:
        if stop_event.is_set():
            return
        results = run_store_search(store, query)
        if not stop_event.is_set():
            self.result_queue.put((generation, store['name'], results))

    def stop_search(self) -> None:
        self.stop_event.set()
        if self.executor:
            self.executor.shutdown(wait=False, cancel_futures=True)
            self.executor = None
        if self.stores_total and self.stores_done < self.stores_total:
            self.status_var.set(
                f'Stopped. {self.stores_done}/{self.stores_total} stores completed.')
        self.search_btn.config(state='normal')
        self.stop_btn.config(state='disabled')

    def clear_results(self, keep_status: bool = False) -> None:
        self.stop_search()
        self.results = []
        self._item_urls.clear()
        self._item_status.clear()
        self._item_prices.clear()
        self.tree.delete(*self.tree.get_children())
        self.stores_total = 0
        self.stores_done = 0
        self.progress.config(value=0, maximum=100)
        if not keep_status:
            self.status_var.set('Results cleared.')

    def _poll_queue(self) -> None:
        try:
            while True:
                generation, store_name, results = self.result_queue.get_nowait()
                if generation != self.search_generation:
                    continue
                self._add_results(results)
                self.stores_done += 1
                self.progress.config(value=self.stores_done)
                if self.stores_done >= self.stores_total:
                    self._finish_search()
                else:
                    self.status_var.set(
                        f'Searching... {self.stores_done}/{self.stores_total} '
                        f'stores done ({store_name} finished).')
        except queue.Empty:
            pass
        self.root.after(100, self._poll_queue)

    def _add_results(self, results: list[ProductResult]) -> None:
        for r in results:
            self.results.append(r)
            if r.status == NO_MATCH:
                values = (r.store, '- no matching products -', '', '', '',
                          'No match', '')
                tag = 'info'
            else:
                values = (r.store, r.title, r.display_price(), r.availability,
                          r.details or r.note,
                          STATUS_LABELS.get(r.status, 'OK'), r.url)
                tag = 'error' if r.status == ERROR else (
                    'info' if r.status in (LINK_ONLY, LOGIN_REQUIRED) else '')
            item = self.tree.insert('', END, values=values)
            self._item_urls[item] = r.url
            self._item_status[item] = tag
            if r.status == OK and r.price is not None:
                self._item_prices[item] = r.price
        self._restripe()

    def _restripe(self) -> None:
        # find the cheapest-priced row so it can be visually highlighted
        best_item, best_price = None, None
        for item, price in self._item_prices.items():
            if best_price is None or price < best_price:
                best_item, best_price = item, price
        for index, item in enumerate(self.tree.get_children()):
            base_tag = self._item_status.get(item, '')
            tags: list[str] = []
            if item == best_item:
                tags.append('best')
            elif base_tag:
                tags.append(base_tag)
            if index % 2 == 0 and item != best_item:
                tags.append('even')
            self.tree.item(item, tags=tuple(t for t in tags if t))

    def _finish_search(self) -> None:
        self.search_btn.config(state='normal')
        self.stop_btn.config(state='disabled')
        hits = [r for r in self.results if r.price is not None]
        best = min((r.price for r in hits), default=None)
        summary = f'Done. {len(hits)} priced results from {self.stores_total} stores.'
        if best is not None:
            summary += f' Best price: R{best:,.2f}.'
        self.status_var.set(summary)
        try:
            history.log_search(self.current_query, self.results)
        except OSError:
            pass

    # ------------------------------------------------------------- table

    def _open_selected(self, _event) -> None:
        item = self.tree.focus()
        url = self._item_urls.get(item, '')
        if url:
            webbrowser.open(url)

    def _on_click(self, event) -> None:
        if self.tree.identify_region(event.x, event.y) != 'cell':
            return
        if self.tree.identify_column(event.x) != '#7':
            return
        row = self.tree.identify_row(event.y)
        url = self._item_urls.get(row, '') if row else ''
        if url:
            webbrowser.open(url)

    def _on_hover(self, event) -> None:
        row = self.tree.identify_row(event.y)
        on_url = (self.tree.identify_region(event.x, event.y) == 'cell'
                  and self.tree.identify_column(event.x) == '#7'
                  and row and self._item_urls.get(row))
        self.tree.configure(cursor='hand2' if on_url else '')

    def _sort_by(self, col: str) -> None:
        reverse = self.sort_reverse.get(col, False)
        items = list(self.tree.get_children())

        def key(item):
            value = self.tree.set(item, col)
            if col == 'price':
                cleaned = value.replace('R', '').replace(',', '').strip()
                try:
                    return (0, float(cleaned))
                except ValueError:
                    return (1, 0.0)
            return (0, value.lower())

        items.sort(key=key, reverse=reverse)
        for index, item in enumerate(items):
            self.tree.move(item, '', index)
        self.sort_reverse[col] = not reverse
        self._restripe()

    # ------------------------------------------------------------- export

    def _export(self, kind: str) -> None:
        if not self.results:
            messagebox.showinfo(APP_TITLE, 'Nothing to export yet - run a search first.')
            return
        query_slug = ''.join(c if c.isalnum() else '_' for c in self.current_query)[:40]
        path = ''
        if kind == 'xlsx':
            path = filedialog.asksaveasfilename(
                defaultextension='.xlsx', initialfile=f'prices_{query_slug}.xlsx',
                filetypes=[('Excel workbook', '*.xlsx')])
            if path:
                export.export_xlsx(path, self.current_query, self.results)
        else:
            path = filedialog.asksaveasfilename(
                defaultextension='.csv', initialfile=f'prices_{query_slug}.csv',
                filetypes=[('CSV file', '*.csv')])
            if path:
                export.export_csv(path, self.current_query, self.results)
        if path:
            self.status_var.set(f'Exported to {path}')

    def _on_close(self) -> None:
        self.stop_event.set()
        if self.executor:
            self.executor.shutdown(wait=False, cancel_futures=True)
        self.root.destroy()


def _selftest(query: str, store_ids: list[str]) -> None:
    """Headless smoke test for the packaged exe: searches the given stores and
    writes results to selftest.txt beside the exe. Run:
    PriceScanner.exe --selftest "rtx 4060" takealot wootware scoop"""
    from core.paths import app_dir
    query = sanitize(query)
    stores = [s for s in load_stores() if not store_ids or s['id'] in store_ids]
    lines = [f'selftest query={query!r} stores={len(stores)}']
    for store in stores:
        try:
            results = run_store_search(store, query)
            first = results[0]
            lines.append(f"{store['id']}: {len(results)} rows status={first.status} "
                         f"first={first.display_price()} {first.title[:60]}")
        except Exception as exc:  # noqa: BLE001
            lines.append(f"{store['id']}: FAIL {type(exc).__name__}: {exc}")
    (app_dir() / 'selftest.txt').write_text('\n'.join(lines), encoding='utf-8')


def main() -> None:
    import sys
    if '--selftest' in sys.argv:
        idx = sys.argv.index('--selftest')
        query = sys.argv[idx + 1] if len(sys.argv) > idx + 1 else 'rtx 4060'
        _selftest(query, sys.argv[idx + 2:])
        return
    root = Tk()
    PriceScannerApp(root)
    root.mainloop()


if __name__ == '__main__':
    main()
