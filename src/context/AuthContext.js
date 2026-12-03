import { createContext, useContext, useState } from 'react';

export const DEMO_SESSION_KEY = 'fijo-demo-session';
const AuthContext = createContext(null);
const demoUser = { name: 'Soledad C.', initials: 'SC', role: 'Administradora' };

function hasDemoSession() {
  try {
    return sessionStorage.getItem(DEMO_SESSION_KEY) === 'active';
  } catch {
    return false;
  }
}

// Demo-only access gate. Real authentication and authorization belong in the backend.
export function AuthProvider({ children }) {
  const [authenticated, setAuthenticated] = useState(hasDemoSession);
  const [signingIn, setSigningIn] = useState(false);
  const signIn = () => {
    if (signingIn || authenticated) return;
    setSigningIn(true);
  };

  // Complete access after the logo finishes its active animation clock.
  // Hidden tabs do not skip the transition.
  const completeSignIn = () => {
    if (!signingIn) return;
    try {
      sessionStorage.setItem(DEMO_SESSION_KEY, 'active');
    } catch { /* Access still works when browser storage is unavailable. */ }
    window.history.replaceState(window.history.state, '', `${window.location.pathname}${window.location.search}#overview`);
    setAuthenticated(true);
    setSigningIn(false);
  };

  const signOut = () => {
    try {
      sessionStorage.removeItem(DEMO_SESSION_KEY);
    } catch { /* Clear the in-memory session regardless of storage availability. */ }
    window.history.replaceState(window.history.state, '', `${window.location.pathname}${window.location.search}`);
    setAuthenticated(false);
    setSigningIn(false);
  };

  return (
    <AuthContext.Provider value={{ authenticated, signingIn, signIn, completeSignIn, signOut, user: authenticated ? demoUser : null }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth requires AuthProvider');
  return context;
}
