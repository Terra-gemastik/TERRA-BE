# TERRA Backend Deployment Guide

## Production Deployment

The TERRA backend is deployed on Vercel at: **https://terra-be.vercel.app**

### Database Connection

The backend connects to a Supabase PostgreSQL database. The connection uses the **non-pooling URL** (`POSTGRES_URL_NON_POOLING`) because psycopg3's async mode requires direct database connections rather than pooled connections.

### Environment Variables

Required environment variables are automatically provided by the Vercel-Supabase integration:

- `POSTGRES_URL_NON_POOLING` - Direct database connection (used by the app)
- `POSTGRES_URL` - Pooled connection (not used due to psycopg3 async limitations)
- `POSTGRES_PRISMA_URL` - For Prisma ORM (if needed)
- `SUPABASE_URL` - Supabase project URL
- `SUPABASE_ANON_KEY` - Public anonymous key
- `SUPABASE_SERVICE_ROLE_KEY` - Service role key for admin operations

### Deployment Steps

1. **Connect Supabase Integration**
   ```bash
   vercel link
   vercel integration add supabase
   ```

2. **Initialize Database Schema**
   - Go to Supabase Dashboard → SQL Editor
   - Run the schema from `terra/db/schema.sql`

3. **Deploy to Production**
   ```bash
   vercel --prod
   ```

4. **Verify Deployment**
   ```bash
   curl https://terra-be.vercel.app/api/health
   # Should return: {"status":"sehat","basis_data":true}
   ```

### API Endpoints

All endpoints are prefixed with `/api`:

- `GET /api/health` - Health check
- `GET /api/api/info` - API information
- `GET /api/docs` - Interactive API documentation (Swagger UI)
- `GET /api/redoc` - Alternative API documentation (ReDoc)

### Key Configuration

The application automatically selects the correct database URL:

```python
# In terra/core/config.py
@property
def db_url(self) -> str:
    """Get the database URL, preferring non-pooling connection."""
    return self.postgres_url_non_pooling or self.database_url
```

This ensures compatibility with psycopg3's async connection requirements.

### Troubleshooting

**Database Connection Issues:**
- Verify Supabase integration is connected: `vercel integration ls`
- Check environment variables: `vercel env ls production`
- Ensure database schema is initialized in Supabase SQL Editor
- Confirm `POSTGRES_URL_NON_POOLING` is available (provided by Vercel-Supabase integration)

**Deployment Issues:**
- Check deployment logs: `vercel logs https://terra-be.vercel.app`
- Verify `vercel.json` configuration is correct
- Ensure all dependencies are in `requirements.txt`

### Local Development

For local development, create a `.env` file:

```env
DATABASE_URL=postgresql://postgres:password@localhost:5432/terra
```

Run locally:
```bash
uvicorn terra.main:app --reload
```

### Notes

- The backend uses FastAPI with async/await throughout
- Database connections use psycopg3 in async mode
- All routes are automatically prefixed with `/api` via `vercel.json`
- The application is deployed as a Vercel serverless function