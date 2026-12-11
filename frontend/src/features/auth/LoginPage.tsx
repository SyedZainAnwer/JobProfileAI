import { zodResolver } from "@hookform/resolvers/zod";
import { Compass } from "lucide-react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Field, Input } from "@/components/ui/Field";
import { errorMessage } from "@/services/api/client";

import { useLogin } from "./useSession";

export const loginSchema = z.object({
  email: z.email("Enter a valid e-mail address"),
  password: z.string().min(1, "Enter your password"),
});

type LoginValues = z.infer<typeof loginSchema>;

export function LoginPage() {
  const login = useLogin();
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<LoginValues>({ resolver: zodResolver(loginSchema), defaultValues: { email: "", password: "" } });

  return (
    <main className="flex min-h-screen items-center justify-center bg-surface px-4">
      <Card className="w-full max-w-sm p-8">
        <div className="mb-6 flex items-center gap-2.5">
          <div className="rounded-lg bg-accent p-1.5 text-accent-fg">
            <Compass aria-hidden className="size-5" />
          </div>
          <div>
            <h1 className="text-lg font-semibold text-fg">JobPilot AI</h1>
            <p className="text-sm text-muted">Sign in to your job search</p>
          </div>
        </div>

        <form noValidate onSubmit={handleSubmit((values) => login.mutate(values))} className="space-y-4">
          <Field label="E-mail" error={errors.email?.message}>
            {(aria) => <Input type="email" autoComplete="username" {...aria} {...register("email")} />}
          </Field>
          <Field label="Password" error={errors.password?.message}>
            {(aria) => <Input type="password" autoComplete="current-password" {...aria} {...register("password")} />}
          </Field>
          {login.isError && (
            <p role="alert" className="rounded-lg bg-danger-soft px-3 py-2 text-sm text-danger">
              {errorMessage(login.error)}
            </p>
          )}
          <Button type="submit" className="w-full" loading={login.isPending}>
            Sign in
          </Button>
        </form>
        <p className="mt-6 text-xs text-muted">
          No account yet? Run <code className="rounded bg-subtle px-1">flask create-user</code> in the backend.
        </p>
      </Card>
    </main>
  );
}
