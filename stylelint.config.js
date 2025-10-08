/** @type {import('stylelint').Config} */
export default {
  ignoreFiles: ["**/node_modules/**", "**/vendor/**"],
  extends: ["stylelint-config-standard"],
  rules: {
    "color-hex-length": "short",
    // Allow existing color utilities in the project
    "color-function-notation": null,
    "color-function-alias-notation": null,
    "alpha-value-notation": null,
    // Keep legacy max-width media queries until refactored
    "media-feature-range-notation": null,
  },
};
