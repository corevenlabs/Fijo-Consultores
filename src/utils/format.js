export const number = value => new Intl.NumberFormat('es-CL').format(value);
export const money = value => new Intl.NumberFormat('es-CL', {
  style: 'currency',
  currency: 'CLP',
  maximumFractionDigits: 0
}).format(value);
export const periodLabel = period => new Date(`${period}-02T12:00:00`).toLocaleDateString('es-CL', {
  month: 'long',
  year: 'numeric'
});
export const dateLabel = date => new Date(date).toLocaleString('es-CL', {
  day: 'numeric',
  month: 'short',
  hour: '2-digit',
  minute: '2-digit',
  timeZone: 'America/Santiago'
});
export const statuses = {
  completed: ['Completado', 'check'],
  pending: ['Por cargar', 'clock'],
  review: ['Necesita revisión', 'alert'],
  blocked: ['Mes bloqueado', 'lock'],
  inactive: ['Desactivado', 'users']
};
