// Декоративный график на экране входа. У него нет связи с данными организации.
export function AuthIllustration() {
  const line = "M6 158 C40 155 48 110 75 119 S113 149 140 128 S178 60 214 82 S260 128 300 90 S342 30 377 53 S407 78 435 60 S464 28 492 18";
  const bars = [14, 21, 17, 26, 34, 20, 35, 44, 32, 25, 28, 42, 29, 48, 37, 46, 60, 53, 38, 49, 26, 39, 43, 62, 52, 33, 22, 38, 64, 48, 54, 72, 58, 46, 56, 73];

  return (
    <svg viewBox="0 0 510 244" fill="none" aria-hidden="true">
      <defs>
        <linearGradient id="area" x1="0" x2="0" y1="0" y2="1">
          <stop stopColor="var(--blue)" stopOpacity=".4" />
          <stop offset="1" stopColor="var(--blue)" stopOpacity="0" />
        </linearGradient>
        <linearGradient id="curve">
          <stop stopColor="#1768d9" />
          <stop offset=".65" stopColor="#48aaff" />
          <stop offset="1" stopColor="#51d9d5" />
        </linearGradient>
        <pattern id="grid" width="54" height="42" patternUnits="userSpaceOnUse">
          <path d="M54 0H0V42" stroke="var(--control)" strokeWidth="1" />
        </pattern>
      </defs>
      <rect x="2" y="2" width="490" height="230" fill="url(#grid)" />
      {bars.map((height, index) => (
        <rect key={index} x={index * 13.5 + 6} y={230 - height} width="7" height={height}
          rx="3.5" fill="var(--blue)" opacity={index % 2 ? ".35" : ".55"} />
      ))}
      <path d={line + "V230H6Z"} fill="url(#area)" />
      <path d={line} stroke="url(#curve)" strokeWidth="4" strokeLinecap="round" />
      <path d="M6 180 Q42 135 80 154 T162 143 T236 140 T326 116 T410 111 T492 86"
        stroke="var(--purple)" strokeWidth="2" strokeDasharray="4 6" strokeLinecap="round" opacity=".8" />
      <path d="M492 18V230" stroke="#52cdc9" strokeDasharray="4 6" />
      <circle cx="492" cy="18" r="16" fill="#51d9d5" opacity=".15" />
      <circle cx="492" cy="18" r="6.5" fill="var(--bg)" stroke="#51d9d5" strokeWidth="3" />
    </svg>
  );
}
