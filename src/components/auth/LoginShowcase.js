import { useEffect, useState } from 'react';
import useReducedMotion from '../../hooks/useReducedMotion';

const scenes = [
  { id: 'documents', image: 'consultores-equipo.jpg', alt: 'Equipo de consultores conversando y revisando información en una oficina', title: <>Menos tareas manuales.<br />Más tranquilidad.</>, description: 'Conecta, revisa y sigue adelante.' },
  { id: 'clients', image: 'consultores-reunion.jpg', alt: 'Profesionales en una reunión de asesoría junto a un computador', title: <>Cada cliente en su lugar.<br />Todo bajo control.</>, description: 'Una vista clara para acompañar a toda tu cartera.' },
  { id: 'balance', image: 'consultores-estrategia.jpg', alt: 'Consultores analizando informes financieros en una reunión de trabajo', title: <>Las cuentas claras.<br />Tu equipo, tranquilo.</>, description: 'Detecta diferencias. Enfócate en lo importante.' },
];

export default function LoginShowcase() {
  const [active, setActive] = useState(0);
  const [hovered, setHovered] = useState(false);
  const [focused, setFocused] = useState(false);
  const [hidden, setHidden] = useState(document.hidden);
  const reducedMotion = useReducedMotion();

  useEffect(() => {
    const onVisibility = () => setHidden(document.hidden);
    document.addEventListener('visibilitychange', onVisibility);
    return () => document.removeEventListener('visibilitychange', onVisibility);
  }, []);

  useEffect(() => {
    if (hovered || focused || hidden || reducedMotion) return;
    const timer = setInterval(() => setActive(index => (index + 1) % scenes.length), 6500);
    return () => clearInterval(timer);
  }, [hovered, focused, hidden, reducedMotion]);

  return (
    <section className={`login-showcase ${hovered || focused || hidden ? 'showcase-paused' : ''}`} aria-label="Conoce Fijo Consultores"
      onMouseEnter={() => setHovered(true)} onMouseLeave={() => setHovered(false)}
      onFocusCapture={() => setFocused(true)} onBlurCapture={event => { if (!event.currentTarget.contains(event.relatedTarget)) setFocused(false); }}>
      <div className="showcase-slides">
        {scenes.map((scene, index) => (
          <div key={scene.id} className={`showcase-slide ${active === index ? 'is-visible' : ''}`} aria-hidden={active !== index}>
            <div className="login-consultant-photo">
              <img src={`${process.env.PUBLIC_URL}/images/login/${scene.image}`} alt={scene.alt} width="1400" height="788"
                decoding="async" fetchPriority={index === 0 ? 'high' : 'low'} />
            </div>
            <div className="showcase-caption"><h2>{scene.title}</h2><p>{scene.description}</p></div>
          </div>
        ))}
      </div>
      <div className="showcase-topics" aria-label="Funcionalidades"><span>Clientes</span><span>Cargas RCV</span><span>Cuadratura</span></div>
    </section>
  );
}
