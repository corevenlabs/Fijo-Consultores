import ClientTable from '../components/ClientTable';

export default function InactiveClientsView({ onDetail }) {
  return (
    <div className="view-enter">
      <div className="page-heading">
        <div>
          <h1>Clientes desactivados<span className="heading-dot">.</span></h1>
          <p>Consulta su historial y reactívalos cuando lo necesites.</p>
        </div>
      </div>
      <ClientTable management inactive onDetail={onDetail} />
    </div>
  );
}
