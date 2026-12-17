import { type ElementType, Fragment } from "react";

/**
 * A heading whose words rise into place one after another when it scrolls into view.
 * Screen readers get the whole text at once.
 */
export function Split({ as: Tag = "h2", text, id, className }: { as?: ElementType; text: string; id?: string; className?: string }) {
  return (
    <Tag id={id} className={`split ${className ?? ""}`} data-reveal aria-label={text}>
      {text.split(" ").map((word, i) => (
        <Fragment key={i}>
          <span className="w" aria-hidden="true">
            <span style={{ transitionDelay: `${i * 55}ms` }}>{word}</span>
          </span>{" "}
        </Fragment>
      ))}
    </Tag>
  );
}
