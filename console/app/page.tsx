import { Bugs, Investigator, Misses, Origin, Outlook, Problem, System } from "@/components/Chapters";
import { Console } from "@/components/Console";
import { Day } from "@/components/Day";
import { Exam, Rule } from "@/components/Exam";
import { Experience } from "@/components/Experience";
import { Fixes } from "@/components/Fixes";
import { Finale } from "@/components/Finale";
import { Header } from "@/components/Header";
import { Hero } from "@/components/Hero";
import { Intro } from "@/components/Intro";
import { Scorecard } from "@/components/Scorecard";
import { Team } from "@/components/Team";
import { Ticker } from "@/components/Ticker";

/** One page from the question to the results: why, how it works, the incidents, the scores, the long run, the lessons, the team. */
export default function Home() {
  return (
    <>
      <Intro />
      <Experience />
      <Header />
      <main>
        <Hero />
        <Ticker />
        <div className="chapters">
          <Problem />
          <Origin />
        </div>
        <Console
          afterFaults={
            <div className="chapters">
              <System />
            </div>
          }
        />
        <div className="chapters">
          <Investigator />
        </div>
        <Scorecard />
        <Day />
        <div className="chapters">
          <Misses />
          <Bugs />
        </div>
        <Team />
        <Rule />
        <Exam />
        <Fixes />
        <div className="chapters">
          <Outlook />
        </div>
        <Finale />
      </main>
      <footer>
        The charts, alerts, answers and the 24-hour run are real recordings from the fault lab. The moving bags and sparks
        are an illustration, and the share that fails follows the recording.
      </footer>
    </>
  );
}
