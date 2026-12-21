import type { SVGProps } from 'react';

export function SproutIcon({ title, ...props }: SVGProps<SVGSVGElement> & { title?: string }) {
  return (
    <svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" {...props}>
      {title ? <title>{title}</title> : null}
      <path
        className="sprout-stem"
        d="M30.8 54.2c0 .9.7 1.6 1.6 1.6s1.6-.7 1.6-1.6V40.2c-1 .3-2 .4-3.2.1v13.9z"
      />
      <path
        className="sprout-top"
        d="M33.2 39.4c6.5-1.3 14.2-7.2 16-16 1.1-5.9-1.3-11.6-1.7-12.5-.3-.6-1-.8-1.5-.5-4.6 2.3-12 4.1-16.6 9.4-3.5 3.9-4.2 9.8-2.3 14.2.7 1.5 2.7 2.3 4.4 2 1.3-.2 2.5-1.3 1.9-3.1z"
      />
      <path
        className="sprout-left"
        d="M28.1 42.1c-3.6-1.1-8.2-1.3-10.7.8-1.7 1.4-1.5 4.2.4 5.5 2.3 1.6 6.3 1.3 9-.5 1.3-1 2.1-2.5 1.3-4-.2-.5-.5-1.1 0-1.6z"
      />
      <path
        className="sprout-right"
        d="M36.4 42.3c3.4-1.3 8-1.7 10.7.2 1.8 1.3 1.7 4.1-.2 5.5-2.2 1.7-6.2 1.6-8.9-.2-1.4-1-2.3-2.5-1.5-4 .2-.5.5-1.1 0-1.5z"
      />
    </svg>
  );
}

function BrandName({ className }: { className?: string }) {
  return (
    <span className={className}>
      <span className="brand-psy">Psy</span>
      <span className="brand-assist">Assist</span>
    </span>
  );
}

export function BrandWordmark({
  size = 'md',
  className = '',
}: {
  size?: 'sm' | 'md' | 'lg';
  className?: string;
}) {
  return (
    <div className={`brand-wordmark brand-wordmark--${size} ${className}`.trim()} aria-label="PsyAssist">
      <SproutIcon className="brand-wordmark-icon" aria-hidden />
      <BrandName className="brand-wordmark-text" />
    </div>
  );
}

export function BrandLoginHero() {
  return (
    <div className="brand-login-hero">
      <BrandWordmark size="lg" />
      <p className="brand-tagline muted">Unterstützung psychosomatischer Versorgung</p>
    </div>
  );
}

export function BrandHeaderMark() {
  return <SproutIcon className="brand-header-icon" aria-hidden />;
}

export function BrandFooter() {
  return (
    <footer className="app-footer">
      <BrandWordmark size="sm" />
    </footer>
  );
}