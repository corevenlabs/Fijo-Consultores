import { useState } from 'react';
import { useAuth } from '../context/AuthContext';
import Icon from '../components/Icon';
import Brand from '../components/auth/Brand';
import LoginShowcase from '../components/auth/LoginShowcase';
import SignInTransition from '../components/auth/SignInTransition';
import './LoginView.css';

export default function LoginView() {
  const { signIn, signingIn, completeSignIn, error } = useAuth();
  const [passwordVisible, setPasswordVisible] = useState(false);
  const [form, setForm] = useState({ username: '', password: '' });

  return (
    <main className="login-page">
      <section className="login-form-side" aria-labelledby="login-heading">
        <Brand />
        <div className="login-form-content">
          <p className="login-eyebrow">BIENVENIDO A TU ESPACIO</p>
          <h1 id="login-heading">Qué bueno<br />tenerte aquí<span>.</span></h1>
          <p className="login-subtitle">Tu operación tributaria, en un solo lugar.</p>
          <form className="login-form" onSubmit={event => { event.preventDefault(); signIn(form); }} aria-busy={signingIn}>
            <fieldset disabled={signingIn}>
              <label className="login-field" htmlFor="login-user">Usuario</label>
              <div className="login-input"><Icon name="user" size={21} /><input id="login-user" name="username" autoComplete="username" placeholder="Ingresa tu usuario" value={form.username} onChange={e => setForm({ ...form, username: e.target.value })} aria-describedby={error ? 'login-error' : undefined} /></div>
              <label className="login-field" htmlFor="login-password">Contraseña</label>
              <div className="login-input"><Icon name="lock" size={20} /><input id="login-password" name="password" type={passwordVisible ? 'text' : 'password'} autoComplete="current-password" placeholder="Ingresa tu contraseña" value={form.password} onChange={e => setForm({ ...form, password: e.target.value })} aria-describedby={error ? 'login-error' : undefined} /><button className="password-toggle" type="button" aria-label={passwordVisible ? 'Ocultar contraseña' : 'Mostrar contraseña'} aria-pressed={passwordVisible} onClick={() => setPasswordVisible(value => !value)}><Icon name={passwordVisible ? 'eyeOff' : 'eye'} size={20} /></button></div>
              {error && <p id="login-error" className="error-text" role="alert">{error}</p>}
              <button className="login-submit" type="submit" disabled={signingIn}><span>{signingIn ? 'Entrando a tu espacio…' : 'Iniciar sesión'}</span><Icon name="arrow" size={22} /></button>
              
            </fieldset>
          </form>
        </div>
        <footer className="login-footer"><span>© 2026 Fijo Consultores</span><span><Icon name="shield" size={17} />Acceso solo para el equipo de Fijo</span></footer>
      </section>
      <LoginShowcase />
      {signingIn && <SignInTransition onComplete={completeSignIn} />}
    </main>
  );
}
