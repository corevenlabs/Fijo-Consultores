import { useEffect, useRef, useState } from 'react';
import { useAuth } from '../context/AuthContext';
import Icon from './Icon';

export default function UserProfile({ busy = false }) {
  const { user, signOut } = useAuth();
  const [open, setOpen] = useState(false);
  const container = useRef(null);
  const trigger = useRef(null);
  const logout = useRef(null);

  useEffect(() => {
    if (!open) return;
    logout.current?.focus();
    const onPointerDown = event => {
      if (!container.current?.contains(event.target)) setOpen(false);
    };
    const onKeyDown = event => {
      if (event.key === 'Escape') {
        event.preventDefault();
        setOpen(false);
        trigger.current?.focus();
      }
    };
    document.addEventListener('pointerdown', onPointerDown);
    document.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('pointerdown', onPointerDown);
      document.removeEventListener('keydown', onKeyDown);
    };
  }, [open]);

  return (
    <div className="user-profile" ref={container} onBlur={event => {
      if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false);
    }}>
      <button ref={trigger} className={`user-profile-trigger ${open ? 'is-open' : ''}`}
        aria-label={`Abrir perfil de ${user.name}`} aria-expanded={open} aria-controls="user-profile-panel"
        onClick={() => setOpen(value => !value)}>
        <span className="top-avatar">{user.initials}</span>
        <span className="user-profile-name"><strong>{user.name}</strong><small>{user.role}</small></span>
        <Icon name="down" size={13} />
      </button>
      {open && (
        <section id="user-profile-panel" className="user-profile-panel" aria-label="Perfil del usuario">
          <div className="user-profile-identity">
            <span className="profile-avatar">{user.initials}</span>
            <div><strong>{user.name}</strong><span>{user.role}</span></div>
          </div>
          <p className="user-profile-session"><span className="status-dot" />Sesión de demostración</p>
          <div className="user-profile-actions">
            <button ref={logout} className="user-profile-logout" disabled={busy} onClick={signOut}>
              <Icon name="logout" size={17} />Cerrar sesión
            </button>
            {busy && <p>Espera a que termine la carga para cerrar sesión.</p>}
          </div>
        </section>
      )}
    </div>
  );
}
