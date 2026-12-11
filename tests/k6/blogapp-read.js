import http from 'k6/http';
import { check, fail, sleep } from 'k6';

const BASE_URL = (__ENV.BASE_URL || 'https://dev.blogapp.todicode.tech').replace(/\/$/, '');
if (
  BASE_URL !== 'https://dev.blogapp.todicode.tech' &&
  !/^http:\/\/127\.0\.0\.1:\d+$/.test(BASE_URL)
) {
  throw new Error('BASE_URL must be dev HTTPS or a loopback test server');
}

const endpoints = ['user', 'posts', 'comments'];
const thresholds = {
  checks: ['rate==1'],
  'http_req_failed{phase:read}': ['rate==0'],
};
for (const endpoint of endpoints) {
  thresholds['http_reqs{phase:read,endpoint:' + endpoint + '}'] = ['count>0'];
  thresholds['http_req_duration{phase:read,endpoint:' + endpoint + '}'] = ['p(95)<1000'];
}

export const options = {
  vus: 1,
  duration: '30s',
  setupTimeout: '30s',
  maxRedirects: 0,
  summaryTrendStats: ['avg', 'min', 'med', 'max', 'p(90)', 'p(95)'],
  thresholds,
};

function params(token, phase, endpoint) {
  return {
    headers: token
      ? { Authorization: 'Bearer ' + token, 'Content-Type': 'application/json' }
      : { 'Content-Type': 'application/json' },
    timeout: '5s',
    tags: { phase, endpoint, name: endpoint },
  };
}

function json(response) {
  try {
    return response.json();
  } catch (_) {
    return null;
  }
}

export function setup() {
  if (!__ENV.K6_USERNAME || !__ENV.K6_PASSWORD) {
    fail('Set K6_USERNAME and K6_PASSWORD to an existing dev test account');
  }

  const login = http.post(
    BASE_URL + '/api/auth/login',
    JSON.stringify({ username: __ENV.K6_USERNAME, password: __ENV.K6_PASSWORD }),
    params(null, 'setup', 'login'),
  );
  const credentials = json(login);
  if (login.status !== 200 || !credentials || !credentials.token) {
    fail('Login failed; check the dev test account. Response body is not logged.');
  }

  const posts = http.get(
    BASE_URL + '/api/post/getAllPosts',
    params(credentials.token, 'setup', 'posts'),
  );
  const items = json(posts);
  const post = Array.isArray(items)
    ? items.find((item) => item && Number.isSafeInteger(item.id) && item.id > 0)
    : null;
  if (posts.status !== 200 || !post) {
    fail('Cannot select a post. Ensure dev contains at least one readable post.');
  }
  return { token: credentials.token, postId: post.id };
}

export default function (data) {
  const requests = [
    ['user', '/api/auth/user'],
    ['posts', '/api/post/getAllPosts'],
    ['comments', '/api/comment/getComments/' + data.postId],
  ];

  for (const [endpoint, path] of requests) {
    const response = http.get(BASE_URL + path, params(data.token, 'read', endpoint));
    const body = json(response);
    check(response, {
      [endpoint + ': HTTP 200 and valid JSON']: (r) =>
        r.status === 200 &&
        (endpoint === 'user'
          ? body !== null && body.username === __ENV.K6_USERNAME
          : Array.isArray(body)),
    });
  }
  sleep(1);
}