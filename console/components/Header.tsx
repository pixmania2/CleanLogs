const LINKS = [
  ["/#story", "How it works"],
  ["/#faults", "Faults"],
  ["/#replay", "Incidents"],
  ["/#scorecard", "Scorecard"],
  ["/case-study/", "Case study"],
];

/** The bar at the top of every page. On the home page, links stay on the page. */
export function Header({ home }: { home: boolean }) {
  return (
    <>
      <a className="skip" href={home ? "#story" : "#content"}>
        Skip to content
      </a>
      <header>
        <a className="logo" href={home ? "#top" : "/"} aria-label={home ? "CleanLogs, back to the top" : "CleanLogs home"}>
          Clean<i>Logs</i>
        </a>
        <nav aria-label="Sections">
          {LINKS.map(([href, text]) => (
            <a key={href} href={home && href.startsWith("/#") ? href.slice(1) : href} className="mono" data-scramble>
              {text}
            </a>
          ))}
        </nav>
      </header>
    </>
  );
}
