import { Link } from "react-router-dom";

function FormLink({ text, linkText, to, id, className = "" }) {
  return (
    <p id={id} className={className}>
      {text}{" "}
      <Link className="link" to={to}>
        {linkText}
      </Link>
    </p>
  );
}

export default FormLink;
