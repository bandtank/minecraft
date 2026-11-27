"""Check the AWS credentials selected by the repo's .env settings."""
import boto3
from botocore.exceptions import ClientError, NoCredentialsError, ProfileNotFound

from tools.environment import load_environment


def check_credentials():
  load_environment()
  session = boto3.Session()
  identity = session.client("sts").get_caller_identity()
  print(f"Credentials for profile '{session.profile_name}' validated successfully.")
  print(f"  Account ID: {identity['Account']}")
  print(f"  User/Role ARN: {identity['Arn']}")


def main():
  try:
    check_credentials()
  except ProfileNotFound:
    print("AWS profile not found. Check AWS_PROFILE in .env and your AWS configuration.")
    return 1
  except NoCredentialsError:
    print("AWS credentials not found. Configure credentials in .env or your AWS profile.")
    return 1
  except ClientError as exc:
    print(f"AWS error: {exc.response['Error']['Message']}")
    return 1
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
