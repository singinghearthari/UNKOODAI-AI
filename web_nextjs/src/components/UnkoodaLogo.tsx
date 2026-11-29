"use client";

interface UnkoodaLogoProps {
  size?: number;
  framed?: boolean;
  className?: string;
}

export function UnkoodaLogo({
  size = 38,
  framed = true,
  className = "",
}: UnkoodaLogoProps) {
  const svgSize = framed ? Math.round(size * 0.746) : size;
  const radius = Math.max(6, Math.round(size * 0.14));

  const svgElement = (
    <svg
      width={svgSize}
      height={svgSize}
      viewBox="0 0 64 64"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-label="UNKOODA AI Icon"
    >
      {/* Warm Amber Right Embrace */}
      <path
        d="M32 53C45 44 54 34.5 54 22.5C54 15 48.2 10.5 41.5 10.5C36.8 10.5 33.8 13.5 32.5 17"
        stroke="#F59E0B"
        strokeWidth={4.6}
        strokeLinecap="round"
      />
      {/* Deep Clinical Teal Tamil "உ" Heart Curve */}
      <path
        d="M32 53C19 44 10 34.5 10 22.5C10 15 15.8 10.5 22.5 10.5C28 10.5 31.5 14.5 31.5 20C31.5 25.2 27.5 28.5 22.5 28.5"
        stroke="#0D9488"
        strokeWidth={4.6}
        strokeLinecap="round"
      />
      {/* 3-Dot Multi-Agent AI Triad */}
      <circle cx="37" cy="24.5" r="2.3" fill="#0F172A" />
      <circle cx="33" cy="31.5" r="2.3" fill="#0D9488" />
      <circle cx="41" cy="31.5" r="2.3" fill="#F59E0B" />
    </svg>
  );

  if (!framed) {
    return <span className={`inline-flex items-center justify-center ${className}`}>{svgElement}</span>;
  }

  return (
    <span
      style={{ width: size, height: size, borderRadius: radius }}
      className={`inline-flex shrink-0 items-center justify-center border border-slate-200 bg-white shadow-2xs ${className}`}
    >
      {svgElement}
    </span>
  );
}
