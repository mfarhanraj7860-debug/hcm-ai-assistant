export type Role = "employee" | "credit_manager" | "product_owner";
export type PagePath =
  "/companies" | "/credits" | "/policies" | "/chat" | "/settings";

export const roleLabels: Record<Role, string> = {
  employee: "Employee",
  credit_manager: "Credit Manager",
  product_owner: "Product Owner",
};

// Mirrors dashboard/main.py route checks, including the settings placeholder.
export const allowedPages: Record<Role, PagePath[]> = {
  employee: ["/credits", "/policies", "/chat", "/settings"],
  credit_manager: ["/credits", "/policies", "/chat", "/settings"],
  product_owner: ["/companies", "/policies", "/chat", "/settings"],
};

export const pageTitles: Record<PagePath, string> = {
  "/companies": "Companies",
  "/credits": "My Credits",
  "/policies": "Policies",
  "/chat": "Chat",
  "/settings": "Admin Settings",
};
