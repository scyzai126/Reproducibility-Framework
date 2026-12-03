import { NextResponse, type NextRequest } from 'next/server';

// A convenience, not the lock: it only checks that a session cookie is present, so a visitor
// with none lands on the login page instead of an app whose every call fails. Whether the
// cookie is genuine is decided by the backend, which guards every /agent route itself.
export function middleware(request: NextRequest) {
  if (request.cookies.has('session')) {
    return NextResponse.next();
  }
  const login = request.nextUrl.clone();
  login.pathname = '/login';
  login.search = '';
  return NextResponse.redirect(login);
}

export const config = {
  // Everything except the login page, the backend proxy, Next's own assets and static files.
  matcher: ['/((?!login|backend|_next|.*\\..*).*)'],
};
