import { Console } from "@/components/Console";
import { Experience } from "@/components/Experience";
import { Finale } from "@/components/Finale";
import { Hero } from "@/components/Hero";
import { Intro } from "@/components/Intro";
import { Scorecard } from "@/components/Scorecard";
import { Ticker } from "@/components/Ticker";

const LINKS = [
  ["#story", "How it works"],
  ["#faults", "Faults"],
  ["#replay", "Incidents"],
  ["#scorecard", "Scorecard"],
];

export default function Home() {
  return (
    <>
      <Intro />
      <Experience />
      <a className="skip" href="#story">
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
      <main>
        <Hero />
        <Ticker />
        <Console />
        <Scorecard />
        <Finale />
      </main>
      <footer>
        The charts, alerts and answers are real recordings from the fault lab. The moving bags and sparks are an
        illustration, and the share that fails follows the recording.
      </footer>
    </>
  );
}
