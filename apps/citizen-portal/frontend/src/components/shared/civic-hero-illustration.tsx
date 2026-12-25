/* eslint-disable @next/next/no-img-element */

/**
 * CivicBridge hero visual featuring the official CivicBridge Gujarat scholarship showcase banner.
 */
export function CivicHeroIllustration() {
  return (
    <div className="relative mx-auto w-full max-w-[600px]">
      <div className="overflow-hidden rounded-lg border border-border-subtle bg-white p-2 shadow-[0_12px_32px_rgba(24,43,73,0.10)]">
        <img
          src="/images/civicbridge-hero.jpg"
          alt="CivicBridge — Making Scholarship Discovery Easier for Every Student in Gujarat"
          width={1600}
          height={900}
          className="block h-auto w-full rounded-md object-cover"
        />
      </div>
    </div>
  );
}
