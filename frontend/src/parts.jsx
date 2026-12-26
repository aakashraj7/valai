export const Badge = ({ text }) => (
  <span className={`badge ${String(text).toLowerCase().replace(/\W+/g, "-")}`}>{text}</span>
);

export const Card = ({ title, children, action }) => (
  <section className="card">
    {title && (
      <header>
        <h2>{title}</h2>
        {action}
      </header>
    )}
    {children}
  </section>
);

export const percent = (value) => (value === null ? "not checked" : `${value}%`);
