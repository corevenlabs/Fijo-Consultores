import { useEffect, useRef, useState } from 'react';
import useReducedMotion from '../../hooks/useReducedMotion';
import './SignInTransition.css';

export const SIGN_IN_CYCLE_MS = 2500;
const LOGO_TIMELINE_MS = 5600;
const ease = value => .5 - .5 * Math.cos(Math.PI * Math.max(0, Math.min(1, value)));
const letters = [
  { text: 'f', x: 82 }, { text: 'i', x: 104 }, { text: 'j', x: 119 },
  { text: 'o', x: 133 }, { text: '.', x: 170 },
];
const symbol = [
  'M10 30h33q2 0 2 2v8q0 2-2 2H10q-2 0-2-2v-8q0-2 2-2Z',
  'M10 46h24q2 0 2 2v8q0 2-2 2H10q-2 0-2-2v-8q0-2 2-2Z',
  'M10 62h7q2 0 2 2v8q0 2-2 2h-7q-2 0-2-2v-8q0-2 2-2Z',
];

// Match the existing Fijo mark and browser typography; no external brand or font assets.
function LogoArtwork() {
  return <>
    <g transform="translate(8 0) skewY(-10) scale(1.25)">
      {symbol.map((d, index) => <path key={d} d={d} data-delay={index * 90} className="fijo-loader-symbol" />)}
    </g>
    <g className="fijo-loader-wordmark">
      {letters.map(({ text, x }, index) => <text key={text} x={x} y="75" data-delay={120 + index * 55} className={text === '.' ? 'fijo-loader-dot' : ''}>{text}</text>)}
    </g>
    <g className="fijo-loader-subtitle">
      {Array.from('CONSULTORES').map((letter, index) => <text key={`${letter}-${index}`} x={85 + index * 10.1} y="96" data-delay={120 + index * 12}>{letter}</text>)}
    </g>
  </>;
}

export default function SignInTransition({ onComplete }) {
  const reducedMotion = useReducedMotion();
  const [hidden, setHidden] = useState(document.hidden);
  const [offscreen, setOffscreen] = useState(false);
  const section = useRef(null);
  const logo = useRef(null);
  const outlines = useRef(null);
  const fills = useRef(null);
  const contours = useRef([]);
  const elapsed = useRef(0);
  const complete = useRef(onComplete);
  complete.current = onComplete;

  useEffect(() => {
    const sync = () => setHidden(document.hidden);
    const hide = () => setHidden(true);
    const show = () => setHidden(document.hidden);
    document.addEventListener('visibilitychange', sync);
    window.addEventListener('pagehide', hide);
    window.addEventListener('pageshow', show);
    let observer;
    if (typeof IntersectionObserver === 'function') {
      observer = new IntersectionObserver(entries => setOffscreen(!entries[0].isIntersecting));
      observer.observe(section.current);
    }
    return () => {
      document.removeEventListener('visibilitychange', sync);
      window.removeEventListener('pagehide', hide);
      window.removeEventListener('pageshow', show);
      observer?.disconnect();
    };
  }, []);

  useEffect(() => {
    // Text uses the same system font as the live logo, with an independent stroke per glyph.
    contours.current = Array.from(outlines.current.querySelectorAll('[data-delay]')).map(node => {
      const length = typeof node.getTotalLength === 'function' ? node.getTotalLength()
        : (typeof node.getComputedTextLength === 'function' ? node.getComputedTextLength() * 3.4 : 120);
      const safeLength = Math.max(length, 1);
      node.style.strokeDasharray = `${safeLength} ${safeLength}`;
      node.style.strokeDashoffset = safeLength;
      return { node, length: safeLength, delay: Number(node.dataset.delay) };
    });
  }, []);

  useEffect(() => {
    const paint = elapsedTime => {
      const time = elapsedTime / SIGN_IN_CYCLE_MS * LOGO_TIMELINE_MS;
      const fill = ease((time - 3100) / 700);
      const fade = 1 - ease((time - 5000) / 600);
      for (const { node, length, delay } of contours.current) {
        node.style.strokeDashoffset = length * (1 - ease((time - delay) / 2650));
      }
      outlines.current.style.opacity = 1 - fill;
      fills.current.style.opacity = fill;
      logo.current.style.opacity = fade;
    };
    if (reducedMotion) {
      logo.current.style.opacity = 1;
      outlines.current.style.opacity = 0;
      fills.current.style.opacity = 1;
      if (hidden || offscreen) return;
      const timer = setTimeout(() => complete.current?.(), 650);
      return () => clearTimeout(timer);
    }
    paint(elapsed.current);
    if (hidden || offscreen) return;
    let frame;
    let previous = performance.now();
    const tick = () => {
      const now = performance.now();
      elapsed.current = Math.min(SIGN_IN_CYCLE_MS, elapsed.current + Math.max(0, now - previous));
      previous = now;
      paint(elapsed.current);
      if (elapsed.current >= SIGN_IN_CYCLE_MS) {
        complete.current?.();
      } else {
        frame = requestAnimationFrame(tick);
      }
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [hidden, offscreen, reducedMotion]);

  return (
    <section ref={section} className="signin-transition fijo-loader" aria-label="Iniciando sesión">
      <span className="sr-only" role="status">Preparando tu espacio en Fijo Consultores.</span>
      <svg className="fijo-loader-svg" viewBox="0 0 205 112" role="img" aria-label="Logo de Fijo Consultores" focusable="false">
        <g ref={logo}>
          <g ref={outlines} className="fijo-loader-outlines"><LogoArtwork /></g>
          <g ref={fills} className="fijo-loader-fills"><LogoArtwork /></g>
        </g>
      </svg>
    </section>
  );
}
