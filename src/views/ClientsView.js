import { useState } from 'react';
import ClientTable from '../components/ClientTable';
import Modal from '../components/Modal';
import Icon from '../components/Icon';
import { useDashboard } from '../context/DashboardContext';
function validRut(value) {
  const clean = value.replace(/[.\-\s]/g, '').toUpperCase();
  if (!/^\d{7,8}[0-9K]$/.test(clean)) return false;
  const digits = clean.slice(0, -1);
  let sum = 0;
  for (let i = digits.length - 1, factor = 2; i >= 0; i--, factor = factor === 7 ? 2 : factor + 1) sum += Number(digits[i]) * factor;
  const result = 11 - sum % 11;
  return clean.at(-1) === (result === 11 ? '0' : result === 10 ? 'K' : String(result));
}
export default function ClientsView({
  onDetail,
  onLoad
}) {
  const {
    addClient
  } = useDashboard();
  const [adding, setAdding] = useState(false);
  const [error, setError] = useState('');
  const [form, setForm] = useState({
    name: '',
    rut: ''
  });
  const submit = e => {
    e.preventDefault();
    if (form.name.trim().length < 3) {
      setError('Escribe un nombre de al menos 3 caracteres.');
      return;
    }
    if (!validRut(form.rut)) {
      setError('Revisa el RUT y su dígito verificador.');
      return;
    }
    try {
      addClient(form);
      setAdding(false);
      setForm({
        name: '',
        rut: ''
      });
      setError('');
    } catch (err) {
      setError(err.message);
    }
  };
  return <div className="view-enter"><div className="page-heading"><div><h1>Tu cartera, organizada<span className="heading-dot">.</span></h1><p>Carga un cliente a la vez o trabaja con varios en un solo paso.</p></div><button className="button primary" onClick={() => {
        setError('');
        setAdding(true);
      }}><Icon name="plus" size={18} />Nuevo cliente</button></div><ClientTable management onDetail={onDetail} onLoad={onLoad} />{adding && <Modal title="Agrega un nuevo cliente" onClose={() => setAdding(false)}><p className="muted">Comienza con sus datos básicos. El historial se conserva aunque lo desactives.</p><form onSubmit={submit}><label className="field">Nombre o razón social<input required maxLength={100} value={form.name} onChange={e => setForm({
            ...form,
            name: e.target.value
          })} placeholder="Ej. Comercial Los Andes" /></label><label className="field">RUT de la empresa<input required value={form.rut} onChange={e => setForm({
            ...form,
            rut: e.target.value
          })} placeholder="Ej. 76.123.456-0" maxLength={14} aria-describedby={error ? 'client-error' : undefined} aria-invalid={!!error} /></label>{error && <p id="client-error" className="error-text" role="alert">{error}</p>}<div className="callout"><Icon name="shield" /><p>No ingreses contraseñas. Esta demostración no conecta cuentas tributarias.</p></div><div className="modal-actions"><button type="button" className="button secondary" onClick={() => setAdding(false)}>Cancelar</button><button className="button primary" type="submit">Agregar cliente<Icon name="plus" size={17} /></button></div></form></Modal>}</div>;
}
