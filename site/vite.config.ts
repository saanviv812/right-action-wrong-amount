import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// The page reads a few numbers from ../results, so the dev server may open files one folder up.
export default defineConfig({ base: "/right-action-wrong-amount/", plugins: [react()], server: { fs: { allow: [".."] } } });
