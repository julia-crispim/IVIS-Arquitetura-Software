import js from "@eslint/js";
import react from "eslint-plugin-react";
import reactHooks from "eslint-plugin-react-hooks";
import globals from "globals";

export default [
  { ignores: ["dist/**", "node_modules/**", "backend/**"] },
  js.configs.recommended,
  {
    files: ["**/*.{js,jsx,mjs}"],
    languageOptions: {
      ecmaVersion: "latest",
      sourceType: "module",
      globals: { ...globals.browser },
      parserOptions: { ecmaFeatures: { jsx: true } },
    },
    settings: { react: { version: "detect" } },
    plugins: { react, "react-hooks": reactHooks },
    rules: {
      ...react.configs.recommended.rules,
      ...react.configs["jsx-runtime"].rules,
      // Regras cl·ssicas de Hooks. Os demais itens do preset "recommended" da v7 s„o regras
      // do React Compiler, que o IVIS n„o utiliza (React 18 sem babel-plugin-react-compiler).
      // exhaustive-deps fica como "error" (o padr„o È "warn") para bloquear dependÍncias faltantes.
      "react-hooks/rules-of-hooks": "error",
      "react-hooks/exhaustive-deps": "error",
      // O projeto n√£o usa TypeScript nem PropTypes; os contratos dos componentes s√£o internos.
      "react/prop-types": "off",
    },
  },
];
