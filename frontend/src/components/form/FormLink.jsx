import { Link } from "react-router-dom";
import { FOCUS_RING } from "../../config/styles";

function FormLink({ text, linkText, to, id, className = "" }) {
  return (
    <p
      id={id}
      className={`m-0 text-center text-[0.9375rem] text-[#41585c] ${className}`}
    >
      {text}{" "}
      <Link
        className={`font-semibold text-[#0b5f58] underline hover:text-[#0f766e] ${FOCUS_RING}`}
        to={to}
      >
        {linkText}
      </Link>
    </p>
  );
}

export default FormLink;
