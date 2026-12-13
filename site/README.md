# JoyStack site

Run `python3 site/build.py` to generate `site/_build/`. The site is static and its module list comes from the repository catalog. Vercel runs this build and publishes the generated directory.

The custom domain is configured in Vercel. Set the DNS record to the value Vercel gives for `joystack.youngjunning.com`. Verify the domain and HTTPS before redirecting the former `/joystack` pages.
