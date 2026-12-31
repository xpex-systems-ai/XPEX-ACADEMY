import { useOrg } from '@components/Contexts/OrgContext'
import { getActivityMediaDirectory, getXpexPrivateMediaUrl } from '@services/media/media'
import React from 'react'

function DocumentPdfActivity({
  activity,
  course,
  orgUuid,
  className,
}: {
  activity: any
  course: any
  orgUuid?: string
  className?: string
}) {
  const org = useOrg() as any
  const resolvedOrgUuid = orgUuid || org?.org_uuid

  return (
    <div className={className ?? "m-0 sm:m-8 bg-zinc-900 sm:rounded-md mt-0 sm:mt-14"}>
      <iframe
        className={className ? "w-full h-full" : "sm:rounded-lg w-full h-[85vh] sm:h-[900px]"}
        src={activity.content?.xpex_private_media === 'xpex-r2-v1' ? getXpexPrivateMediaUrl(activity.activity_uuid) : getActivityMediaDirectory(
          resolvedOrgUuid,
          course?.course_uuid,
          activity.activity_uuid,
          activity.content.filename,
          'documentpdf'
        )}
      />
    </div>
  )
}

export default DocumentPdfActivity
