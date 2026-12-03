function FormHeader({ title, className = "" }) {
  return (
    <h2
      className={`m-0 text-center text-[2rem] font-bold text-[#0b3c41] ${className}`}
    >
      {title}
    </h2>
  );
}

export default FormHeader;
