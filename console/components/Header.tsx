const LINKS = [
  ["#problem", "Why"],
  ["#story", "How it works"],
  ["#replay", "Incidents"],
  ["#scorecard", "Scorecard"],
  ["#day", "24 hours"],
  ["#team", "The team"],
];

/** The bar at the top of the page. */
export function Header() {
  return (
    <>
      <a className="skip" href="#problem">
        Skip to content
      </a>
      <header>
        <a className="logo" href="#top" aria-label="CleanLogs, back to the top">
          Clean<i>Logs</i>
        </a>
        <nav aria-label="Sections">
          {LINKS.map(([href, text]) => (
            <a key={href} href={href} className="mono" data-scramble>
              {text}
            </a>
          ))}
        </nav>
      </header>
    </>
  );
}
