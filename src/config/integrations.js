// REACT_APP_* values are public build configuration, never secrets.
export const integrationConfig = Object.freeze({
  apiBaseUrl: (process.env.REACT_APP_API_BASE_URL || '/api').replace(/\/+$/, ''),
  timeoutMs: 15000,
  timeZone: 'America/Santiago',
});
