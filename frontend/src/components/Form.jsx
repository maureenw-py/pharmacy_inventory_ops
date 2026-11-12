function Form({ onSubmit, children }) {
  return (
    <main>
      <form onSubmit={onSubmit} noValidate>
        {children}
      </form>
    </main>
  );
}

export default Form;
