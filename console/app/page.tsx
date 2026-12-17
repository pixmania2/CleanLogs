import { Console } from "@/components/Console";
import { Scorecard } from "@/components/Scorecard";

export default function Home() {
  return (
    <>
      <header>
        <b>
          Clean<i>Logs</i>
        </b>
        <nav>
          <a href="#story">How it works</a>
          <a href="#replay">Incidents</a>
          <a href="#scorecard">Scorecard</a>
        </nav>
      </header>
      <main>
        <Console />
        <Scorecard />
      </main>
      <footer>
        The charts, alerts and answers are real recordings from the fault lab. The moving bags and sparks are an
        illustration, and the share that fails follows the recording.
      </footer>
    </>
  );
}
