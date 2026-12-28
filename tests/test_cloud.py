import asyncio
from datetime import UTC, datetime

import pytest
from activity.cloud import Cloud, CloudConflict, CloudDenied, CloudError, read_endpoint, sign
from aiohttp import ClientSession
from fake_cloud import FakeCloud


def run(work, **options):
    async def main():
        fake = FakeCloud()
        address, clock = await fake.start(), [0.0]
        async with ClientSession() as session:
            try:
                await work(fake, Cloud(session, address + "/photos", options.get("bucket", "photos"), "K", options.get("secret", "S"), lambda: clock[0]), clock)
            finally:
                await fake.stop()
    asyncio.run(main())


def test_signature_is_the_one_from_the_documentation_of_aws():
    # "GET Object" in the examples of Signature Version 4 for S3
    empty = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    got = sign("GET", "examplebucket.s3.amazonaws.com", "/test.txt", {}, {"Range": "bytes=0-9", "x-amz-content-sha256": empty, "x-amz-date": "20130524T000000Z"}, empty,
               "AKIAIOSFODNN7EXAMPLE", "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY", datetime(2013, 5, 24, tzinfo=UTC), "us-east-1")
    assert got.endswith("Signature=f0e8bdb87c964420e857bd35b5d6ed310bd44f0170aba48dd91039c6036bdb41")


def test_put_get_list():
    async def work(fake, cloud, _clock):
        fake.page = 2
        for n in range(5):
            await cloud.put(f"2026-12-28/101112-ab12/{n}.hap", b"x%d" % n, 5)
        assert await cloud.get("2026-12-28/101112-ab12/3.hap") == b"x3" and await cloud.get("no.hap") is None
        assert len(await cloud.names("2026-12-28/")) == 5 and await cloud.names("2027") == []
    run(work)


def test_twice_is_no_problem_and_nothing_is_overwritten():
    async def work(fake, cloud, _clock):
        await cloud.put("a", b"1", 5)
        await cloud.put("a", b"1", 5)
        with pytest.raises(CloudConflict):
            await cloud.put("a", b"2", 5)
        assert fake.files == {"a": b"1"} and cloud.up
    run(work)


def test_an_answer_that_got_lost():
    async def work(fake, cloud, clock):
        fake.mode = "lost answer"
        with pytest.raises(CloudError):
            await cloud.put("a", b"1", 5)
        fake.mode, clock[0] = "ok", 100
        await cloud.put("a", b"1", 5)
        assert cloud.fine
    run(work)


def test_waits_longer_after_every_failure():
    async def work(fake, cloud, clock):
        fake.mode, pauses = "down", []
        for _ in range(8):
            with pytest.raises(CloudError):
                await cloud.put("a", b"1", 5)
            assert not cloud.up
            pauses.append(cloud.pause)
            clock[0] += cloud.pause
        assert pauses == [5, 10, 20, 40, 80, 160, 300, 300] and not cloud.denied
        fake.mode = "ok"
        await cloud.put("a", b"1", 5)
        assert cloud.up and cloud.fine
    run(work)


def test_no_answer_in_time():
    async def work(fake, cloud, _clock):
        fake.mode = "hang"
        with pytest.raises(CloudError):
            await cloud.put("a", b"1", .3)
    run(work)


@pytest.mark.parametrize("options", [{"secret": "wrong"}, {"bucket": "other"}])
def test_wrong_keys_and_wrong_bucket(options):
    async def work(_fake, cloud, _clock):
        with pytest.raises(CloudDenied) as err:
            await cloud.put("a", b"1", 5)
        assert cloud.denied and cloud.pause == 300 and "wrong" not in str(err.value)
    run(work, **options)


def test_address():
    assert read_endpoint(" https://abc.eu.r2.cloudflarestorage.com/photos ") == "https://abc.eu.r2.cloudflarestorage.com"
    for bad in ("", "abc", "http://abc.r2.cloudflarestorage.com", "https://user:pass@abc.com", "ftp://x"):
        with pytest.raises(ValueError):
            read_endpoint(bad)
