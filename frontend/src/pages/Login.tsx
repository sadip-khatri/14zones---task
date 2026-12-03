import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { z } from "zod";
import { homeFor } from "@/auth/ProtectedRoute";
import { useAuth } from "@/auth/AuthContext";
import { Alert, Button, Card, Input } from "@/components/ui";
import { ApiError } from "@/lib/api";

const schema = z.object({
  email: z.string().min(1, "Email is required").email("Enter a valid email address"),
  password: z.string().min(1, "Password is required"),
});
type FormData = z.infer<typeof schema>;

export default function Login() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: string } | null)?.from;
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormData>({ resolver: zodResolver(schema) });

  const onSubmit = async (data: FormData) => {
    setServerError(null);
    try {
      const user = await login(data.email, data.password);
      navigate(from && from !== "/login" ? from : homeFor(user.role), { replace: true });
    } catch (e) {
      setServerError(e instanceof ApiError ? e.message : "Something went wrong. Please try again.");
    }
  };

  return (
    <div className="mx-auto max-w-md pt-8">
      <h1 className="mb-1 text-center text-2xl font-bold">Welcome back</h1>
      <p className="mb-6 text-center text-sm text-slate-600">Log in to manage your bookings.</p>
      <Card>
        <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
          {serverError && <Alert>{serverError}</Alert>}
          <Input label="Email" type="email" autoComplete="email" error={errors.email?.message} {...register("email")} />
          <Input label="Password" type="password" autoComplete="current-password" error={errors.password?.message} {...register("password")} />
          <Button type="submit" loading={isSubmitting} className="w-full">
            Log in
          </Button>
        </form>
      </Card>
      <p className="mt-4 text-center text-sm text-slate-600">
        New here?{" "}
        <Link to="/register" className="font-medium text-brand-600 hover:underline">
          Create an account
        </Link>
      </p>
      <Card className="mt-6 bg-slate-50 text-xs text-slate-600">
        <p className="mb-1 font-semibold text-slate-700">Demo accounts</p>
        <p>Customer: customer@example.com / Customer@123</p>
        <p>Admin: admin@example.com / Admin@12345</p>
      </Card>
    </div>
  );
}
