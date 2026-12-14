import { useEffect, useId, useRef, useState } from 'react';
import type { KeyboardEvent } from 'react';
import styles from './StockSearch.module.css';

type Stock = { symbol: string; name: string };
type Props = {
  stocks: readonly Stock[];
  onSelect: (symbol: string) => void;
  disabled?: boolean;
};

const normalize = (value: string) => value.toLowerCase().replace(/[^a-z0-9]/g, '');
const limit = 7;

function search(stocks: readonly Stock[], query: string) {
  const term = normalize(query.trim().replace(/^nse\s*:/i, ''));
  if (!term) return [];
  return stocks.flatMap(stock => {
    const symbol = normalize(stock.symbol);
    const name = normalize(stock.name);
    if (!symbol.includes(term) && !name.includes(term)) return [];
    const score = symbol === term || name === term ? 0
      : symbol.startsWith(term) || name.startsWith(term) ? 1 : 2;
    return [{ stock, score }];
  }).sort((a, b) => a.score - b.score || a.stock.symbol.localeCompare(b.stock.symbol));
}

export default function StockSearch({ stocks, onSelect, disabled = false }: Props) {
  const listId = useId();
  const [query, setQuery] = useState('');
  const [activeSymbol, setActiveSymbol] = useState<string | null>(null);
  const activeOption = useRef<HTMLButtonElement>(null);
  const open = !disabled && !!query.trim();
  const matches = open ? search(stocks, query) : [];
  const visible = matches.slice(0, limit);
  const active = visible.findIndex(({ stock }) => stock.symbol === activeSymbol);
  const expanded = visible.length > 0;
  const ambiguous = matches.length > 1 && (matches[0].score !== 0 || matches[1].score === 0);

  useEffect(() => {
    activeOption.current?.scrollIntoView?.({ block: 'nearest' });
  }, [activeSymbol]);

  function edit(value: string) {
    setQuery(value);
    setActiveSymbol(null);
  }

  function choose(stock: Stock) {
    edit('');
    onSelect(stock.symbol);
  }

  function handleKey(event: KeyboardEvent<HTMLInputElement>) {
    if (!open || event.nativeEvent.isComposing) return;
    if (event.key === 'Escape') {
      event.preventDefault();
      edit('');
    } else if (event.key === 'Enter') {
      event.preventDefault();
      if (active >= 0) choose(visible[active].stock);
      else if (activeSymbol === null && expanded && !ambiguous) choose(visible[0].stock);
    } else if (expanded && (event.key === 'ArrowDown' || event.key === 'ArrowUp')) {
      event.preventDefault();
      const next = event.key === 'ArrowDown' ? active + 1 : active < 1 ? visible.length - 1 : active - 1;
      setActiveSymbol(visible[next % visible.length].stock.symbol);
    }
  }

  return (
    <div className={styles.search}>
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
        <circle cx="10" cy="10" r="7" /><path d="M15 15L22 22" />
      </svg>
      <input type="text" role="combobox" autoComplete="off" spellCheck={false} disabled={disabled}
        placeholder="Find a company or symbol" aria-label="Find a company or symbol"
        aria-expanded={expanded} aria-controls={expanded ? listId : undefined} aria-autocomplete="list"
        aria-activedescendant={active >= 0 ? listId + '-' + active : undefined}
        value={query} onChange={e => edit(e.target.value)} onBlur={() => edit('')} onKeyDown={handleKey} />
      {open && (
        <div className={styles.popup}>
          {expanded && <div role="listbox" aria-label="Matching stocks" id={listId} className={styles.list}>
            {visible.map(({ stock }, index) => (
              <button key={stock.symbol} type="button" role="option" tabIndex={-1}
                aria-label={stock.symbol + ' ' + stock.name}
                id={listId + '-' + index} aria-selected={index === active}
                ref={index === active ? activeOption : undefined}
                onMouseDown={e => e.preventDefault()} onClick={() => choose(stock)}>
                <strong>{stock.symbol}</strong>
                <span>{stock.name}</span>
              </button>
            ))}
          </div>}
          {!expanded ? <p role="status">No match in the {stocks.length} saved stocks.</p>
            : ambiguous && <p role="status">
              {matches.length > limit && 'Showing ' + limit + ' of ' + matches.length + '. '}
              Select a stock or use ↑ ↓ and Enter.
            </p>}
        </div>
      )}
    </div>
  );
}
