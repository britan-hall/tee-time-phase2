# Deploy the pages

The API does not serve the pages. They are files in `ui/`, uploaded to the website bucket.

## Create the bucket

Sign in at the AWS console and open **S3**. Do this once. The group and production use this same bucket.

Choose **Create bucket**. Name it `tee-time-<username>` (lowercase, no spaces, unique across AWS). Pick a region and remember it. Leave **ACLs disabled**. Clear **Block all public access** and check the acknowledgement. Leave the other settings on their defaults, then choose **Create bucket**.

Open the bucket, **Permissions**, **Bucket policy**, **Edit**. Paste the policy below and replace both copies of `BUCKET` with the bucket name. Save. Anyone can read objects. The public cannot upload or delete.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "PublicRead",
      "Effect": "Allow",
      "Principal": "*",
      "Action": "s3:GetObject",
      "Resource": "arn:aws:s3:::BUCKET/*"
    }
  ]
}
```

Open **Properties**, **Static website hosting**, **Edit**. Enable it, choose **Host a static website**, and set the index document to `index.html`. Save. Copy the **Bucket website endpoint**. That is the site address.

## Upload

The [Deploy workflow](deploy-github-actions.md) writes `DEPLOY_URL` from the load balancer and syncs `ui/` for you. The steps below are the same upload by hand.

Do this from your fork, after the API answers `curl -s http://PUBLIC_IP/health`. In `ui/config.js`, replace `YOUR_DNS_NAME` with that public IP, or with the Elastic IP hostname if you associated one. Leave `http://` in place. Do not add a port. Commit and push that change if the group should share it, then upload.

From the project root:

```bash
aws s3 sync ui/ s3://tee-time-<username> --region us-east-1 --delete
```

Replace `<username>` with the name you gave the bucket. Change `--region` if the bucket is not in `us-east-1`. Open the bucket website endpoint.

Run the same command after you change a page. It does not restart the API.

To upload from the console instead, open the bucket, choose **Objects**, then **Upload**, and add every file in `ui/`. `index.html` must stay named `index.html`.
