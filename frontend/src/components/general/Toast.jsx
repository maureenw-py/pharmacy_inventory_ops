import toast, { Toaster } from "react-hot-toast";

export const notify = {
  success: (message) => toast.success(message, { duration: 3000 }),
  error: (message) => toast.error(message, { duration: 3000 }),
};

export default function AppToaster() {
  return (
    <Toaster
      position="top-center"
      containerStyle={{ top: "50%", transform: "translateY(-50%)" }}
    />
  );
}
