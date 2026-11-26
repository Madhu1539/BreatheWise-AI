export const saveTokens = (at: string, rt: string) => { localStorage.setItem("access_token", at); localStorage.setItem("refresh_token", rt); };
export const clearTokens = () => { localStorage.removeItem("access_token"); localStorage.removeItem("refresh_token"); };
export const getAccessToken = () => typeof window !== "undefined" ? localStorage.getItem("access_token") : null;
export const getRefreshToken = () => typeof window !== "undefined" ? localStorage.getItem("refresh_token") : null;
export const isAuthenticated = () => !!getAccessToken();
