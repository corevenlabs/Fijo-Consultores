import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { api, onUnauthorized, setCsrfToken } from '../services/api';

const AuthContext = createContext(null);

// Autenticación real contra el backend: cookie de sesión HttpOnly + token CSRF en memoria.
export function AuthProvider({ children }) {
  const [checking, setChecking] = useState(true);
  const [user, setUser] = useState(null);
  const [signingIn, setSigningIn] = useState(false);
  const [error, setError] = useState('');
  const pending = useRef(null);

  const clear = useCallback(() => {
    setCsrfToken(null);
    setUser(null);
    setSigningIn(false);
  }, []);

  useEffect(() => {
    onUnauthorized(clear);
    let active = true;
    api.auth.session()
      .then(session => { if (active) { setCsrfToken(session.csrfToken); setUser(session.user); } })
      .catch(() => {})
      .finally(() => { if (active) setChecking(false); });
    return () => { active = false; };
  }, [clear]);

  const signIn = async ({ username, password } = {}) => {
    if (signingIn || user) return;
    setError('');
    if (!username || !password) {
      setError('Ingresa tu usuario y contraseña.');
      return;
    }
    setSigningIn(true);
    try {
      const session = await api.auth.signIn({ username, password });
      setCsrfToken(session.csrfToken);
      pending.current = session.user;
    } catch (err) {
      setSigningIn(false);
      setError(err.status === 401 ? 'Usuario o contraseña incorrectos.' : err.message);
    }
  };

  // El acceso se concede cuando el servidor respondió y la animación del logo terminó.
  const completeSignIn = () => {
    if (!signingIn) return;
    if (!pending.current) {
      setSigningIn(false);
      return;
    }
    window.history.replaceState(window.history.state, '', `${window.location.pathname}${window.location.search}#overview`);
    setUser(pending.current);
    pending.current = null;
    setSigningIn(false);
  };

  const signOut = async () => {
    try { await api.auth.signOut(); } catch { /* la sesión local se limpia igual */ }
    window.history.replaceState(window.history.state, '', `${window.location.pathname}${window.location.search}`);
    clear();
  };

  return (
    <AuthContext.Provider value={{ checking, authenticated: !!user, signingIn, signIn, completeSignIn, signOut, user, error }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth requires AuthProvider');
  return context;
}
