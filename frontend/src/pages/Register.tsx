import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useNavigate } from "react-router-dom";
import { z } from "zod";
import { useAuth } from "@/auth/AuthContext";
import { Alert, Button, Card, Input } from "@/components/ui";
import { applyApiErrors, PHONE_REGEX } from "@/lib/forms";

const schema = z
  .object({
    full_name: z.string().trim().min(2, "Enter your full name").max(120),
    email: z.string().min(1, "Email is required").email("Enter a valid email address"),
    phone: z.string().trim().refine((v) => v === "" || PHONE_REGEX.test(v), "Enter a valid phone number"),
    password: z
      .string()
      .min(8, "Use at least 8 characters")
      .max(72, "Use at most 72 characters")
      .refine((v) => /[A-Za-z]/.test(v) && /\d/.test(v), "Include at least one letter and one number"),
    confirm: z.string().min(1, "Confirm your password"),
  })
  .refine((d) => d.password === d.confirm, { path: ["confirm"], message: "Passwords do not match" });
type FormData = z.infer<typeof schema>;

export default function Register() {
  const { register: signUp } = useAuth();
  const navigate = useNavigate();
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<FormData>({ resolver: zodResolver(schema), defaultValues: { phone: "" } });

  const onSubmit = async (data: FormData) => {
    setServerError(null);
    try {
      await signUp({ email: data.email, full_name: data.full_name, password: data.password, phone: data.phone || undefined });
      navigate("/dashboard", { replace: true });
    } catch (e) {
      setServerError(applyApiErrors(e, setError, ["email", "full_name", "password", "phone"]));
    }
  };

  return (
    <div className="mx-auto max-w-md pt-8">
      <h1 className="mb-1 text-center text-2xl font-bold">Create your account</h1>
      <p className="mb-6 text-center text-sm text-slate-600">Book trusted services in a few clicks.</p>
      <Card>
        <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
          {serverError && <Alert>{serverError}</Alert>}
          <Input label="Full name" autoComplete="name" error={errors.full_name?.message} {...register("full_name")} />
          <Input label="Email" type="email" autoComplete="email" error={errors.email?.message} {...register("email")} />
          <Input label="Phone (optional)" type="tel" autoComplete="tel" placeholder="+977 98XXXXXXXX" error={errors.phone?.message} {...register("phone")} />
          <Input
            label="Password"
            type="password"
            autoComplete="new-password"
            hint="8+ characters with a letter and a number"
            error={errors.password?.message}
            {...register("password")}
          />
          <Input label="Confirm password" type="password" autoComplete="new-password" error={errors.confirm?.message} {...register("confirm")} />
          <Button type="submit" loading={isSubmitting} className="w-full">
            Sign up
          </Button>
        </form>
      </Card>
      <p className="mt-4 text-center text-sm text-slate-600">
        Already registered?{" "}
        <Link to="/login" className="font-medium text-brand-600 hover:underline">
          Log in
        </Link>
      </p>
    </div>
  );
}
