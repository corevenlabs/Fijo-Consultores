import Icon from './Icon';
import { statuses } from '../utils/format';
export default function StatusBadge({
  status
}) {
  const [label, icon] = statuses[status] || statuses.pending;
  return <span className={`badge ${status}`}><Icon name={icon} size={13} />{label}</span>;
}
