import highlighter from "highlight.js/lib/core";
import bash from "highlight.js/lib/languages/bash";
import javascript from "highlight.js/lib/languages/javascript";
import python from "highlight.js/lib/languages/python";

const LANGUAGES = { curl: bash, JavaScript: javascript, Python: python };
for (const [name, language] of Object.entries(LANGUAGES)) highlighter.registerLanguage(name.toLowerCase(), language);

export const highlight = (language: keyof typeof LANGUAGES, code: string) => highlighter.highlight(code, { language: language.toLowerCase() }).value;
