import bg from "../../assets/bg.png";

function Form({ onSubmit, children }) {
  return (
    <main className="relative grid min-h-screen place-items-center overflow-hidden bg-[#f3f8f8] p-2 text-[#0f2a2e]">
      <img
        src={bg}
        alt=""
        className="absolute inset-0 h-full w-full object-cover"
      />

      <div className="relative w-full max-w-md rounded-xl border-2 border-[#c5d6d8] bg-white p-6 shadow-md sm:p-8">
        <form onSubmit={onSubmit} noValidate className="grid gap-0">
          {children}
        </form>
      </div>
    </main>
  );
}

export default Form;
