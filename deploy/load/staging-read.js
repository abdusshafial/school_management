import http from 'k6/http'
import { check, sleep } from 'k6'

const origin = (__ENV.K6_STAGING_URL || '').replace(/\/$/, '')
const token = __ENV.K6_ACCESS_TOKEN

if (!/^https:\/\/[^/?#]+$/.test(origin) || !token) {
  throw new Error('Set K6_STAGING_URL to the authorized HTTPS staging origin and K6_ACCESS_TOKEN to a staging token.')
}

export const options = {
  stages: [
    { duration: '15s', target: 2 },
    { duration: '25s', target: 5 },
    { duration: '10s', target: 0 },
  ],
  thresholds: {
    http_req_duration: ['p(95)<500'],
    http_req_failed: ['rate<0.01'],
    checks: ['rate>0.99'],
  },
}

export default function () {
  const params = { headers: { Authorization: 'Bearer ' + token }, timeout: '10s', redirects: 0 }
  const responses = http.batch([
    ['GET', origin + '/api/v1/students/?page_size=25', null, params],
    ['GET', origin + '/api/v1/communication/notices/?published=true&page_size=4', null, params],
  ])
  check(responses[0], { 'student directory returns 200': response => response.status === 200 })
  check(responses[1], { 'notice feed returns 200': response => response.status === 200 })
  sleep(1)
}
