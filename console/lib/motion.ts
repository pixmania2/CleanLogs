/** Scroll and section state that the effects share, updated by the Experience component. */
export const motion = {
  velocity: 0, // Pixels per frame, signed: positive when scrolling down.
  progress: 0, // 0 at the top of the page, 1 at the bottom.
  section: "hero",
  mouseX: 0, // -1 to 1 across the window.
  mouseY: 0,
};

export const prefersCalm = () => matchMedia("(prefers-reduced-motion:reduce)").matches;

export const isPhone = () => matchMedia("(max-width:900px)").matches;

export const finePointer = () => matchMedia("(hover:hover) and (pointer:fine)").matches;
