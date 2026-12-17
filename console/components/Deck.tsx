import { DECK, FAMILY_NAMES, FAULTS, type Incident, familyOf, shortHarm } from "@/lib/incidents";

/** The 12 faults as cards. The story and the replay show the same deck. */
export function Deck({ selected, onPick }: { selected: Incident; onPick: (incident: Incident) => void }) {
  return (
    <div className="deck">
      {DECK.map((incident) => (
        <button
          key={incident.name}
          type="button"
          className={`card ${familyOf(incident)}`}
          aria-pressed={incident === selected}
          onClick={() => onPick(incident)}
        >
          <small>{FAMILY_NAMES[familyOf(incident)]}</small>
          <b>{FAULTS[incident.name]}</b>
          <span>{shortHarm(incident)}</span>
        </button>
      ))}
    </div>
  );
}
