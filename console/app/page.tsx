import { Console } from "@/components/Console";
import { Experience } from "@/components/Experience";
import { Finale } from "@/components/Finale";
import { Header } from "@/components/Header";
import { Hero } from "@/components/Hero";
import { Intro } from "@/components/Intro";
import { Scorecard } from "@/components/Scorecard";
import { Ticker } from "@/components/Ticker";

export default function Home() {
  return (
    <>
      <Intro />
      <Experience />
      <Header home />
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
