export const publicDemo = process.env.NEXT_PUBLIC_PUBLIC_DEMO === "1";
export const adminLoginAvailable = !publicDemo || process.env.NEXT_PUBLIC_HOSTED_ADMIN === "1";
