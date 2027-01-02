import 'flag-icons/css/flag-icons.min.css';
import { cn } from '@/lib/utils';
import { resolveCountryMeta } from '../lib/countries';

interface CountryFlagProps {
  /** Preferred: ISO alpha-3 code from QuFin's 87-country registry (e.g. 'USA', 'EMU', 'CZE', 'XKX', 'FRO', 'IMN'). */
  countryCode?: string | null;
  /** Fallback currency code (e.g. 'USD', 'EUR', 'GBP', 'JPY'). */
  currency?: string | null;
  /** Fallback country display name (e.g. 'Czech Republic', 'Spain'). */
  countryName?: string | null;
  size?: 'sm' | 'md' | 'lg';
  className?: string;
}

const SIZE_CLASSES: Record<NonNullable<CountryFlagProps['size']>, string> = {
  sm: 'h-[12px] w-[16px] text-[12px]',
  md: 'h-[15px] w-[20px] text-[15px]',
  lg: 'h-[20px] w-[27px] text-[20px]'
};

/**
 * Renders an exact, offline official SVG flag for every one of QuFin's 87 economies
 * via the MIT-licensed `flag-icons` package (includes Euro Area `eu`, Kosovo `xk`,
 * Faroe Islands `fo`, Isle of Man `im`, Brunei `bn`, Bosnia `ba`, etc.).
 * Works identically on Windows/macOS/Linux without broken flag emojis.
 */
export function CountryFlag({
  countryCode,
  currency,
  countryName,
  size = 'md',
  className
}: CountryFlagProps) {
  const meta = resolveCountryMeta(countryCode, currency, countryName);

  if (!meta) {
    const fallbackText = (countryCode || currency || '??').slice(0, 3).toUpperCase();
    return (
      <span
        role='img'
        aria-label={`${fallbackText} badge`}
        className={cn(
          'border-border bg-muted text-muted-foreground inline-flex shrink-0 items-center justify-center rounded-[2px] border font-mono text-[8px] font-semibold',
          SIZE_CLASSES[size],
          className
        )}
      >
        {fallbackText.slice(0, 2)}
      </span>
    );
  }

  return (
    <span
      role='img'
      aria-label={`${meta.name} flag`}
      title={`${meta.name} (${meta.iso3} · ${meta.currency})`}
      className={cn(
        'fi border-border/70 inline-block shrink-0 overflow-hidden rounded-[2px] border bg-cover bg-center shadow-xs',
        `fi-${meta.iso2}`,
        SIZE_CLASSES[size],
        className
      )}
    />
  );
}
