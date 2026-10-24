import api from './client.js'


export async function fetchTeamOptions(signal) {
  const teams = []
  let page = 1
  while (true) {
    const { data } = await api.get('/admin/teams/', {
      params: { page, page_size: 100 },
      signal,
    })
    teams.push(...data.results)
    if (!data.has_next) return teams
    page += 1
  }
}
