import { useEffect, useRef } from 'react';
import Icon from './Icon';
export default function Modal({
  title,
  children,
  onClose,
  wide = false
}) {
  const ref = useRef(null);
  useEffect(() => {
    const previous = document.activeElement;
    const dialog = ref.current;
    if (typeof dialog.showModal === 'function') dialog.showModal();else dialog.setAttribute('open', '');
    return () => {
      if (typeof dialog.close === 'function') dialog.close();else dialog.removeAttribute('open');
      previous?.focus();
    };
  }, []);
  return <dialog ref={ref} className={`modal ${wide ? 'wide' : ''}`} onCancel={e => {
    e.preventDefault();
    onClose();
  }} onClick={e => {
    if (e.target === ref.current) onClose();
  }} aria-labelledby="dialog-title"><div className="modal-header"><h2 id="dialog-title">{title}</h2><button className="icon-button" aria-label="Cerrar ventana" onClick={onClose}><Icon name="close" /></button></div>{children}</dialog>;
}
