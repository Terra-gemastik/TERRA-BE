# TERRA Backend - Vercel Deployment Guide

## Fixed Issues

### 1. Updated `vercel.json` Configuration
The original configuration used the deprecated `builds` and `routes` format. Updated to use the modern `rewrites` format:

```json
{
  "$schema": "https://openapi.vercel.sh/vercel.json",
  "rewrites": [
    {
      "source": "/(.*)",
      "destination": "/api/index"
    }
  ]
}
```

This ensures all requests are properly routed to the FastAPI application.

### 2. Created `.vercelignore`
Added file to exclude unnecessary files from deployment, reducing bundle size and deployment time.

## Deployment Steps

### Prerequisites
1. Vercel account connected to your GitHub repository
2. PostgreSQL database (Neon recommended for serverless)
3. Environment variables configured

### Step 1: Configure Environment Variables

In your Vercel project settings, add these environment variables:

**Required:**
```bash
DATABASE_URL=postgresql://user:pass@host-pooler.region.aws.neon.tech/terra?sslmode=require
```

**Optional (with defaults):**
```bash
DB_CONNECT_TIMEOUT=10
DB_STATEMENT_TIMEOUT_MS=8000
USE_MOCK_CLASSIFIER=true
CONFIDENCE_THRESHOLD=0.60
DEFAULT_RADIUS_KM=50
GEOTAG_TOLERANCE_KM=25
MEDIA_BASE_URL=https://media.terra.invalid/penawaran
APP_DEEP_LINK_BASE=terra://penawaran
```

### Step 2: Database Setup

1. Create a Neon database (or any PostgreSQL provider)
2. Get the **pooled connection string** (with `-pooler` in hostname)
3. Run the schema initialization:

```bash
# Locally, with DATABASE_URL set
python scripts/init_db.py
```

Or manually execute `terra/db/schema.sql` in your database.

### Step 3: Deploy to Vercel

#### Option A: Via Vercel CLI
```bash
cd TERRA-BE
vercel --prod
```

#### Option B: Via Git Push
```bash
git add .
git commit -m "Fix Vercel deployment configuration"
git push origin main
```

Vercel will automatically deploy on push if connected to your repository.

### Step 4: Verify Deployment

Test these endpoints:

```bash
# Health check
curl https://your-app.vercel.app/health

# API info
curl https://your-app.vercel.app/api/info

# API documentation
open https://your-app.vercel.app/docs

# Test registration (no auth required)
curl -X POST https://your-app.vercel.app/onboarding/petani \
  -H "Content-Type: application/json" \
  -d '{
    "nama": "Test Farmer",
    "koordinat": {"latitude": -6.8118, "longitude": 107.6175},
    "komoditas_utama": ["tomat"]
  }'
```

## Troubleshooting

### Issue: 404 on all routes
**Cause:** Old `vercel.json` format not working
**Solution:** Use the updated `vercel.json` with `rewrites` (already fixed)

### Issue: 503 Database errors
**Cause:** DATABASE_URL not set or incorrect
**Solution:** 
1. Check environment variables in Vercel dashboard
2. Ensure using **pooled** connection string (with `-pooler`)
3. Verify database is accessible from Vercel's region

### Issue: Module import errors
**Cause:** Missing dependencies or incorrect Python version
**Solution:**
1. Ensure `requirements.txt` is complete
2. Vercel uses Python 3.9 by default
3. Check deployment logs in Vercel dashboard

### Issue: Cold start timeouts
**Cause:** Database connection timeout
**Solution:**
1. Reduce `DB_CONNECT_TIMEOUT` to 5-8 seconds
2. Use connection pooling (Neon, Supabase, or PgBouncer)
3. Optimize imports in `api/index.py`

## Architecture Notes

### File Structure
```
TERRA-BE/
├── api/
│   └── index.py          # Vercel entrypoint (imports terra.main:app)
├── terra/
│   ├── main.py           # FastAPI app factory
│   ├── core/             # Shared utilities
│   ├── db/               # Database schema & seed
│   └── modules/          # Feature modules (9 total)
├── config/               # YAML rule files
├── vercel.json           # Deployment configuration
└── requirements.txt      # Python dependencies
```

### How Routing Works
1. All requests hit Vercel's edge
2. `vercel.json` rewrites `/(.*) → /api/index`
3. `api/index.py` imports `terra.main:app`
4. FastAPI handles routing to module endpoints

### Environment Differences
- **Local:** `uvicorn terra.main:app --reload`
- **Vercel:** Serverless functions via `api/index.py`
- **No code changes needed** - same app, different entry point

## Post-Deployment

### Update Frontend
Once backend is deployed and working, update the frontend:

```bash
# TERRA-FE/.env
EXPO_PUBLIC_API_URL=https://your-app.vercel.app
```

### Monitor
- Check Vercel dashboard for function logs
- Monitor database connection pool usage
- Watch for cold start performance

### Scale
- Vercel automatically scales serverless functions
- Database pooling handles concurrent connections
- Consider upgrading Vercel plan for higher limits

## Support

If deployment still fails after following this guide:
1. Check Vercel deployment logs
2. Verify all environment variables are set
3. Test database connection separately
4. Review FastAPI startup logs for import errors