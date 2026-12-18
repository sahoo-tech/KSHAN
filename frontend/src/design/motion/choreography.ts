export const MOTION_EASE = [0.22, 1, 0.36, 1] as const;

export const pageTransition = {
  initial: { opacity: 0, y: 12 },
  animate: { opacity: 1, y: 0, transition: { duration: 0.36, ease: MOTION_EASE } },
  exit: { opacity: 0, y: -8, transition: { duration: 0.22, ease: MOTION_EASE } },
};

export const editorialReveal = {
  hidden: { opacity: 0, y: 20 },
  visible: (delay = 0) => ({
    opacity: 1,
    y: 0,
    transition: { duration: 0.55, delay, ease: MOTION_EASE },
  }),
};

export const drawerSlide = {
  initial: { opacity: 0, x: 24 },
  animate: { opacity: 1, x: 0, transition: { duration: 0.28, ease: MOTION_EASE } },
  exit: { opacity: 0, x: 24, transition: { duration: 0.2, ease: MOTION_EASE } },
};
